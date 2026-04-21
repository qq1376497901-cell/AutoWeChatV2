package com.autowechat.service.impl;

import com.autowechat.domain.entity.WechatUser;
import com.autowechat.domain.enums.UserLevel;
import com.autowechat.domain.enums.UserType;
import com.autowechat.domain.repository.WechatUserRepository;
import com.autowechat.dto.contact.ContactCleanupResponse;
import com.autowechat.dto.contact.ContactSyncResponse;
import com.autowechat.dto.contact.WechatContactPayload;
import com.autowechat.service.ContactSyncService;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.transaction.Transactional;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.ConnectException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class ContactSyncServiceImpl implements ContactSyncService {

    // Keep each delete statement safely below SQLite expression/parameter limits.
    private static final int SQLITE_DELETE_BATCH_SIZE = 300;

    private final WechatUserRepository wechatUserRepository;
    private final ObjectMapper objectMapper;
    private final HttpClient httpClient;
    private final String wechatBaseUrl;

    public ContactSyncServiceImpl(
            WechatUserRepository wechatUserRepository,
            ObjectMapper objectMapper,
            @Value("${autowechat.wechat.base-url:http://127.0.0.1:5030}") String wechatBaseUrl
    ) {
        this.wechatUserRepository = wechatUserRepository;
        this.objectMapper = objectMapper;
        this.wechatBaseUrl = normalizeBaseUrl(wechatBaseUrl);
        this.httpClient = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(10)).build();
    }

    @Override
    @Transactional
    public ContactSyncResponse syncContacts() {
        List<WechatContactPayload> contacts = fetchContacts();
        LocalDateTime now = LocalDateTime.now();
        Map<String, WechatContactPayload> uniqueByUserName = new LinkedHashMap<>();

        for (WechatContactPayload wc : contacts) {
            if (wc.userName() == null || wc.userName().isBlank()) {
                continue;
            }
            if (!Boolean.TRUE.equals(wc.isFriend())) {
                continue;
            }
            if (!isPersonContact(wc.userName())) {
                continue;
            }
            uniqueByUserName.put(wc.userName(), wc);
        }
        List<WechatContactPayload> personContacts = new ArrayList<>(uniqueByUserName.values());
        int syncedCount = personContacts.size();
        int cleanupCandidateCount = countCleanupCandidates(uniqueByUserName.keySet());

        if (uniqueByUserName.isEmpty()) {
            return new ContactSyncResponse(0, cleanupCandidateCount, personContacts);
        }

        List<String> userNames = new ArrayList<>(uniqueByUserName.keySet());
        List<WechatUser> existingUsers = wechatUserRepository.findByUserNameIn(userNames);
        Map<String, WechatUser> existingByUserName = new LinkedHashMap<>(existingUsers.size());
        for (WechatUser existing : existingUsers) {
            existingByUserName.put(existing.getUserName(), existing);
        }

        List<WechatUser> usersToUpdate = new ArrayList<>();
        List<WechatUser> usersToInsert = new ArrayList<>();

        for (WechatContactPayload wc : uniqueByUserName.values()) {
            WechatUser existing = existingByUserName.get(wc.userName());
            if (existing != null) {
                existing.setNickName(wc.nickName());
                existing.setAlias(wc.alias());
                existing.setRemark(wc.remark());
                existing.setFriend(wc.isFriend());
                existing.setUpdatedAt(now);
                usersToUpdate.add(existing);
                continue;
            }

            WechatUser contact = new WechatUser();
            contact.setUserName(wc.userName());
            contact.setUserType(UserType.CONTACT);
            contact.setNickName(wc.nickName());
            contact.setAlias(wc.alias());
            contact.setRemark(wc.remark());
            contact.setFriend(wc.isFriend());
            contact.setLevel(UserLevel.C);
            contact.setStarred(false);
            contact.setUnreadCount(0);
            contact.setCreatedAt(now);
            contact.setUpdatedAt(now);
            usersToInsert.add(contact);
        }

        if (!usersToUpdate.isEmpty()) {
            wechatUserRepository.saveAll(usersToUpdate);
        }
        if (!usersToInsert.isEmpty()) {
            wechatUserRepository.saveAll(usersToInsert);
        }

        return new ContactSyncResponse(syncedCount, cleanupCandidateCount, personContacts);
    }

    @Override
    @Transactional
    public ContactCleanupResponse cleanupStaleContacts(List<String> keepUserNames) {
        Set<String> keepUserNameSet = buildKeepUserNameSet(keepUserNames);
        if (keepUserNameSet.isEmpty()) {
            // Safety guard: avoid accidental full-table deletion on empty upstream data.
            return new ContactCleanupResponse(0);
        }

        List<WechatUser> localPersonContacts = findLocalPersonContacts();
        List<WechatUser> staleContacts = localPersonContacts.stream()
                .filter(user -> !keepUserNameSet.contains(user.getUserName()))
                .toList();

        if (staleContacts.isEmpty()) {
            return new ContactCleanupResponse(0);
        }

        List<Long> staleIds = staleContacts.stream().map(WechatUser::getId).toList();
        int deletedCount = deleteByChunks(staleIds, SQLITE_DELETE_BATCH_SIZE);
        return new ContactCleanupResponse(deletedCount);
    }

    private List<WechatContactPayload> fetchContacts() {
        String query = "format=" + URLEncoder.encode("json", StandardCharsets.UTF_8);
        String endpoint = wechatBaseUrl + "/api/v1/contact?" + query;
        HttpRequest request = HttpRequest.newBuilder(URI.create(endpoint))
                .timeout(Duration.ofSeconds(30))
                .GET()
                .build();
        try {
            HttpResponse<String> response = httpClient.send(request, HttpResponse.BodyHandlers.ofString());
            if (response.statusCode() < 200 || response.statusCode() >= 300) {
                throw new ResponseStatusException(
                        HttpStatusCode.valueOf(response.statusCode()),
                        "Wechat API error: " + response.body()
                );
            }
            return parseContacts(response.body());
        } catch (IOException e) {
            if (isConnectFailure(e)) {
                throw new ResponseStatusException(
                        HttpStatus.SERVICE_UNAVAILABLE,
                        "Cannot connect to Wechat API service. Please ensure it is running (127.0.0.1:5030)."
                );
            }
            throw new ResponseStatusException(
                    HttpStatus.INTERNAL_SERVER_ERROR,
                    "Sync contacts failed: " + e.getMessage()
            );
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new ResponseStatusException(
                    HttpStatus.INTERNAL_SERVER_ERROR,
                    "Sync contacts failed: request interrupted."
            );
        } catch (UncheckedIOException e) {
            throw new ResponseStatusException(
                    HttpStatus.INTERNAL_SERVER_ERROR,
                    "Sync contacts failed: " + e.getMessage()
            );
        }
    }

    private List<WechatContactPayload> parseContacts(String body) {
        try {
            JsonNode root = objectMapper.readTree(body);
            JsonNode items = root.path("items");
            if (!items.isArray()) {
                return List.of();
            }
            List<WechatContactPayload> contacts = new ArrayList<>();
            for (JsonNode node : items) {
                WechatContactPayload payload = objectMapper.convertValue(node, WechatContactPayload.class);
                if (payload != null) {
                    contacts.add(payload);
                }
            }
            return contacts;
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    private boolean isConnectFailure(IOException e) {
        if (e instanceof ConnectException) {
            return true;
        }
        Throwable cause = e.getCause();
        while (cause != null) {
            if (cause instanceof ConnectException) {
                return true;
            }
            cause = cause.getCause();
        }
        return false;
    }

    private String normalizeBaseUrl(String baseUrl) {
        String value = baseUrl == null ? "" : baseUrl.trim();
        if (value.endsWith("/")) {
            return value.substring(0, value.length() - 1);
        }
        return value;
    }

    private int countCleanupCandidates(Set<String> keepUserNameSet) {
        if (keepUserNameSet == null || keepUserNameSet.isEmpty()) {
            return 0;
        }
        List<WechatUser> localPersonContacts = findLocalPersonContacts();
        int staleCount = 0;
        for (WechatUser user : localPersonContacts) {
            if (!keepUserNameSet.contains(user.getUserName())) {
                staleCount++;
            }
        }
        return staleCount;
    }

    private Set<String> buildKeepUserNameSet(List<String> keepUserNames) {
        if (keepUserNames != null && !keepUserNames.isEmpty()) {
            Set<String> result = new LinkedHashSet<>();
            for (String keepUserName : keepUserNames) {
                if (isPersonContact(keepUserName)) {
                    result.add(keepUserName);
                }
            }
            return result;
        }

        List<WechatContactPayload> contacts = fetchContacts();
        Set<String> result = new HashSet<>();
        for (WechatContactPayload contact : contacts) {
            if (contact.userName() == null || contact.userName().isBlank()) {
                continue;
            }
            if (!Boolean.TRUE.equals(contact.isFriend())) {
                continue;
            }
            if (!isPersonContact(contact.userName())) {
                continue;
            }
            result.add(contact.userName());
        }
        return result;
    }

    private List<WechatUser> findLocalPersonContacts() {
        return wechatUserRepository.findPersonContacts(UserType.CONTACT, "wxid_%", "gh_%", "%@chatroom");
    }

    private int deleteByChunks(List<Long> ids, int batchSize) {
        if (ids == null || ids.isEmpty()) {
            return 0;
        }
        int safeBatchSize = Math.max(1, batchSize);
        int deleted = 0;
        for (int from = 0; from < ids.size(); from += safeBatchSize) {
            int to = Math.min(from + safeBatchSize, ids.size());
            List<Long> chunk = ids.subList(from, to);
            deleted += wechatUserRepository.deleteByIdIn(chunk);
        }
        return deleted;
    }

    private boolean isPersonContact(String userName) {
        if (userName == null || userName.isBlank()) {
            return false;
        }
        if (userName.endsWith("@chatroom")) {
            return false;
        }
        return userName.startsWith("wxid_");
    }
}
