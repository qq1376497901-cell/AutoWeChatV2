package com.autowechat.service.impl;

import com.autowechat.domain.entity.Message;
import com.autowechat.domain.entity.WechatUser;
import com.autowechat.domain.repository.MessageRepository;
import com.autowechat.domain.repository.WechatUserRepository;
import com.autowechat.dto.message.MessageSyncRequest;
import com.autowechat.dto.message.MessageSyncResponse;
import com.autowechat.service.MessageSyncService;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.persistence.EntityNotFoundException;
import jakarta.transaction.Transactional;
import java.io.IOException;
import java.net.ConnectException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class MessageSyncServiceImpl implements MessageSyncService {

    private final MessageRepository messageRepository;
    private final WechatUserRepository wechatUserRepository;
    private final ObjectMapper objectMapper;
    private final HttpClient httpClient;
    private final String wechatBaseUrl;

    public MessageSyncServiceImpl(
            MessageRepository messageRepository,
            WechatUserRepository wechatUserRepository,
            ObjectMapper objectMapper,
            @Value("${autowechat.wechat.base-url:http://127.0.0.1:5030}") String wechatBaseUrl
    ) {
        this.messageRepository = messageRepository;
        this.wechatUserRepository = wechatUserRepository;
        this.objectMapper = objectMapper;
        this.wechatBaseUrl = normalizeBaseUrl(wechatBaseUrl);
        this.httpClient = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(10)).build();
    }

    @Override
    @Transactional
    public MessageSyncResponse syncMessages(MessageSyncRequest request) {
        WechatUser contact = wechatUserRepository.findFirstByUserName(request.talkerWxid())
                .orElseThrow(() -> new EntityNotFoundException("Contact not found"));

        LocalDate endDate = parseDateOrDefault(request.timeEnd(), LocalDate.now(), "time_end");
        LocalDate startDate = parseDateOrDefault(request.timeStart(), endDate.minusDays(7), "time_start");
        if (startDate.isAfter(endDate)) {
            throw new IllegalArgumentException("time_start cannot be later than time_end");
        }

        List<JsonNode> rawMessages = fetchChatlog(request.talkerWxid(), startDate, endDate, request.resolvedLimit());
        List<MessageCandidate> candidates = prepareCandidates(rawMessages, request.talkerWxid());
        List<MessageCandidate> newCandidates = filterNewCandidates(candidates);

        if (!newCandidates.isEmpty()) {
            LocalDateTime now = LocalDateTime.now();
            List<Message> rows = new ArrayList<>(newCandidates.size());
            for (MessageCandidate candidate : newCandidates) {
                Message row = new Message();
                row.setWechatSeq(candidate.wechatSeq());
                row.setWechatMsgId(candidate.wechatMsgId());
                row.setTalkerId(contact.getId());
                row.setTalkerWxid(candidate.talkerWxid());
                row.setChatroom(candidate.chatroom());
                row.setSenderWxid(candidate.senderWxid());
                row.setSenderName(candidate.senderName());
                row.setSelf(candidate.self());
                row.setMsgType(candidate.msgType());
                row.setSubType(candidate.subType());
                row.setContent(candidate.content());
                row.setRead(candidate.read());
                row.setMsgTime(candidate.msgTime());
                row.setCreatedAt(now);
                rows.add(row);
            }
            messageRepository.saveAll(rows);
        }

        updateContactSnapshot(contact, candidates);
        return new MessageSyncResponse(newCandidates.size(), rawMessages);
    }

    private List<JsonNode> fetchChatlog(String talkerWxid, LocalDate startDate, LocalDate endDate, int limit) {
        List<JsonNode> all = new ArrayList<>();
        int offset = 0;
        int batchSize = 200;
        while (all.size() < limit) {
            int currentBatch = Math.min(batchSize, limit - all.size());
            String endpoint = buildChatlogEndpoint(talkerWxid, startDate, endDate, currentBatch, offset);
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
                JsonNode root = objectMapper.readTree(response.body());
                JsonNode batch = root.isArray() ? root : root.path("items");
                if (!batch.isArray() || batch.isEmpty()) {
                    break;
                }
                for (JsonNode node : batch) {
                    all.add(node);
                }
                offset += batch.size();
                if (batch.size() < currentBatch) {
                    break;
                }
            } catch (IOException e) {
                if (isConnectFailure(e)) {
                    throw new ResponseStatusException(
                            HttpStatus.SERVICE_UNAVAILABLE,
                            "Cannot connect to Wechat API service. Please ensure it is running (127.0.0.1:5030)."
                    );
                }
                throw new ResponseStatusException(
                        HttpStatus.INTERNAL_SERVER_ERROR,
                        "Sync messages failed: " + e.getMessage()
                );
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new ResponseStatusException(
                        HttpStatus.INTERNAL_SERVER_ERROR,
                        "Sync messages failed: request interrupted."
                );
            }
        }
        return all;
    }

    private List<MessageCandidate> prepareCandidates(List<JsonNode> rawMessages, String defaultTalkerWxid) {
        List<MessageCandidate> candidates = new ArrayList<>();
        Set<Long> seenSeq = new HashSet<>();
        for (JsonNode node : rawMessages) {
            Long wechatSeq = firstNonNullLong(node.path("seq"), node.path("id"));
            if (wechatSeq == null || seenSeq.contains(wechatSeq)) {
                continue;
            }
            LocalDateTime msgTime = parseMessageTime(node.path("time").asText(null));
            if (msgTime == null) {
                continue;
            }
            seenSeq.add(wechatSeq);
            MessageCandidate candidate = new MessageCandidate(
                    wechatSeq,
                    parseLong(node.path("id")),
                    textOrDefault(node.path("talker"), defaultTalkerWxid),
                    node.path("isChatRoom").asBoolean(false),
                    textOrNull(node.path("sender")),
                    textOrNull(node.path("senderName")),
                    node.path("isSelf").asBoolean(false),
                    parseInt(node.path("type"), 1),
                    parseInt(node.path("subType"), 0),
                    textOrNull(node.path("content")),
                    node.path("isSelf").asBoolean(false),
                    msgTime
            );
            candidates.add(candidate);
        }
        return candidates;
    }

    private List<MessageCandidate> filterNewCandidates(List<MessageCandidate> candidates) {
        if (candidates.isEmpty()) {
            return List.of();
        }
        List<Long> seqs = candidates.stream().map(MessageCandidate::wechatSeq).toList();
        Set<Long> existingSeqs = new HashSet<>();
        int chunkSize = 500;
        for (int i = 0; i < seqs.size(); i += chunkSize) {
            int end = Math.min(i + chunkSize, seqs.size());
            List<Long> chunk = seqs.subList(i, end);
            List<Message> existing = messageRepository.findByWechatSeqIn(chunk);
            for (Message row : existing) {
                if (row.getWechatSeq() != null) {
                    existingSeqs.add(row.getWechatSeq());
                }
            }
        }
        List<MessageCandidate> newRows = new ArrayList<>();
        for (MessageCandidate candidate : candidates) {
            if (!existingSeqs.contains(candidate.wechatSeq())) {
                newRows.add(candidate);
            }
        }
        return newRows;
    }

    private void updateContactSnapshot(WechatUser contact, List<MessageCandidate> candidates) {
        if (candidates.isEmpty()) {
            return;
        }
        MessageCandidate latest = candidates.stream()
                .max((a, b) -> a.msgTime().compareTo(b.msgTime()))
                .orElse(null);
        if (latest == null) {
            return;
        }
        if (contact.getLastMsgTime() == null || latest.msgTime().isAfter(contact.getLastMsgTime())) {
            contact.setLastMsgTime(latest.msgTime());
            contact.setLastMsgContent(latest.content());
        }
        contact.setUpdatedAt(LocalDateTime.now());
        wechatUserRepository.save(contact);
    }

    private String buildChatlogEndpoint(
            String talkerWxid,
            LocalDate startDate,
            LocalDate endDate,
            int limit,
            int offset
    ) {
        String timeValue = startDate.format(DateTimeFormatter.ISO_LOCAL_DATE)
                + "~"
                + endDate.format(DateTimeFormatter.ISO_LOCAL_DATE);
        return wechatBaseUrl
                + "/api/v1/chatlog?format=json"
                + "&talker=" + encode(talkerWxid)
                + "&time=" + encode(timeValue)
                + "&limit=" + limit
                + "&offset=" + offset;
    }

    private LocalDate parseDateOrDefault(String value, LocalDate fallback, String fieldName) {
        if (value == null || value.isBlank()) {
            return fallback;
        }
        try {
            return LocalDate.parse(value, DateTimeFormatter.ISO_LOCAL_DATE);
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException(fieldName + " must be in YYYY-MM-DD format");
        }
    }

    private LocalDateTime parseMessageTime(String raw) {
        if (raw == null || raw.isBlank()) {
            return null;
        }
        String value = raw.trim();
        try {
            return OffsetDateTime.parse(value, DateTimeFormatter.ISO_OFFSET_DATE_TIME).toLocalDateTime();
        } catch (DateTimeParseException ignored) {
        }
        try {
            return LocalDateTime.parse(value, DateTimeFormatter.ISO_LOCAL_DATE_TIME);
        } catch (DateTimeParseException ignored) {
        }
        try {
            return LocalDateTime.parse(value.replace("+08:00", ""), DateTimeFormatter.ISO_LOCAL_DATE_TIME);
        } catch (DateTimeParseException ignored) {
        }
        try {
            return LocalDateTime.parse(value, DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss"));
        } catch (DateTimeParseException ignored) {
        }
        return null;
    }

    private Long firstNonNullLong(JsonNode first, JsonNode second) {
        Long v1 = parseLong(first);
        return v1 != null ? v1 : parseLong(second);
    }

    private Long parseLong(JsonNode node) {
        if (node == null || node.isMissingNode() || node.isNull()) {
            return null;
        }
        if (node.isNumber()) {
            return node.longValue();
        }
        String text = node.asText("").trim();
        if (text.isEmpty()) {
            return null;
        }
        try {
            return Long.parseLong(text);
        } catch (NumberFormatException ignored) {
            return null;
        }
    }

    private int parseInt(JsonNode node, int defaultValue) {
        if (node == null || node.isMissingNode() || node.isNull()) {
            return defaultValue;
        }
        if (node.isInt() || node.isLong()) {
            return node.asInt();
        }
        try {
            return Integer.parseInt(node.asText().trim());
        } catch (Exception ignored) {
            return defaultValue;
        }
    }

    private String textOrDefault(JsonNode node, String defaultValue) {
        String value = textOrNull(node);
        return value == null || value.isBlank() ? defaultValue : value;
    }

    private String textOrNull(JsonNode node) {
        if (node == null || node.isMissingNode() || node.isNull()) {
            return null;
        }
        String value = node.asText(null);
        return value == null || value.isBlank() ? null : value;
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

    private String encode(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }

    private String normalizeBaseUrl(String baseUrl) {
        String value = baseUrl == null ? "" : baseUrl.trim();
        if (value.endsWith("/")) {
            return value.substring(0, value.length() - 1);
        }
        return value;
    }

    private record MessageCandidate(
            Long wechatSeq,
            Long wechatMsgId,
            String talkerWxid,
            Boolean chatroom,
            String senderWxid,
            String senderName,
            Boolean self,
            Integer msgType,
            Integer subType,
            String content,
            Boolean read,
            LocalDateTime msgTime
    ) {
    }
}
