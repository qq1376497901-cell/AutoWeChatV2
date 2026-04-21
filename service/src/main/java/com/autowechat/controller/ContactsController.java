package com.autowechat.controller;

import com.autowechat.domain.entity.WechatUser;
import com.autowechat.domain.enums.UserLevel;
import com.autowechat.domain.enums.UserType;
import com.autowechat.domain.repository.WechatUserRepository;
import com.autowechat.dto.contact.ContactCleanupRequest;
import com.autowechat.dto.contact.ContactCleanupResponse;
import com.autowechat.dto.contact.ContactListResponse;
import com.autowechat.dto.contact.ContactSyncResponse;
import com.autowechat.dto.contact.ContactView;
import com.autowechat.service.ContactSyncService;
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.persistence.EntityNotFoundException;
import java.time.LocalDateTime;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/contacts")
public class ContactsController {

    private final WechatUserRepository wechatUserRepository;
    private final ContactSyncService contactSyncService;

    public ContactsController(WechatUserRepository wechatUserRepository, ContactSyncService contactSyncService) {
        this.wechatUserRepository = wechatUserRepository;
        this.contactSyncService = contactSyncService;
    }

    /**
     * 分页查询联系人列表，支持关键词、等级、星标过滤。
     */
    @GetMapping
    public ContactListResponse listContacts(
            @RequestParam(defaultValue = "1") int page,
            @RequestParam(name = "page_size", defaultValue = "20") int pageSize,
            @RequestParam(required = false) String keyword,
            @RequestParam(required = false) String level,
            @RequestParam(name = "is_starred", required = false) Boolean isStarred,
            @RequestParam(name = "sort_by", defaultValue = "updated_at") String sortBy,
            @RequestParam(name = "sort_order", defaultValue = "desc") String sortOrder
    ) {
        int safePage = Math.max(1, page);
        int safePageSize = Math.min(100, Math.max(1, pageSize));

        List<WechatUser> users = wechatUserRepository.findAll().stream()
                .filter(u -> UserType.CONTACT.equals(u.getUserType()))
                .filter(u -> matchesKeyword(u, keyword))
                .filter(u -> matchesLevel(u, level))
                .filter(u -> isStarred == null || Boolean.TRUE.equals(u.getStarred()) == isStarred)
                .sorted(buildComparator(sortBy, sortOrder))
                .toList();

        long total = users.size();
        int from = Math.min((safePage - 1) * safePageSize, users.size());
        int to = Math.min(from + safePageSize, users.size());
        List<ContactView> items = users.subList(from, to).stream().map(this::toContactView).toList();
        return new ContactListResponse(items, total, safePage, safePageSize);
    }

    /**
     * 同步联系人数据到本地库。
     */
    @PostMapping("/sync")
    public ContactSyncResponse syncContacts() {
        return contactSyncService.syncContacts();
    }

    /**
     * 清理本地多余联系人（不在保留名单中的联系人会被清理）。
     */
    @PostMapping("/cleanup")
    public ContactCleanupResponse cleanupContacts(@RequestBody(required = false) ContactCleanupRequest request) {
        return contactSyncService.cleanupStaleContacts(request == null ? null : request.keepUserNames());
    }

    /**
     * 查询单个联系人详情。
     */
    @GetMapping("/{contactId}")
    public ContactView getContact(@PathVariable Long contactId) {
        WechatUser user = wechatUserRepository.findById(contactId).orElseThrow(() -> new EntityNotFoundException("Contact not found"));
        return toContactView(user);
    }

    /**
     * 更新联系人基础信息（昵称、备注、等级、星标、描述）。
     */
    @PutMapping("/{contactId}")
    public ContactView updateContact(@PathVariable Long contactId, @RequestBody UpdateContactRequest payload) {
        WechatUser user = wechatUserRepository.findById(contactId).orElseThrow(() -> new EntityNotFoundException("Contact not found"));
        if (payload.remark() != null) user.setRemark(payload.remark());
        if (payload.nickName() != null) user.setNickName(payload.nickName());
        if (payload.level() != null) {
            try {
                user.setLevel(UserLevel.valueOf(payload.level().trim().toUpperCase(Locale.ROOT)));
            } catch (IllegalArgumentException ignored) {
                // Keep existing level for invalid input.
            }
        }
        if (payload.isStarred() != null) user.setStarred(payload.isStarred());
        if (payload.description() != null) user.setDescription(payload.description());
        user.setUpdatedAt(LocalDateTime.now());
        return toContactView(wechatUserRepository.save(user));
    }

    /**
     * 切换联系人星标状态。
     */
    @PatchMapping("/{contactId}/star")
    public ToggleStarResult toggleStar(@PathVariable Long contactId) {
        WechatUser user = wechatUserRepository.findById(contactId).orElseThrow(() -> new EntityNotFoundException("Contact not found"));
        user.setStarred(!Boolean.TRUE.equals(user.getStarred()));
        user.setUpdatedAt(LocalDateTime.now());
        wechatUserRepository.save(user);
        return new ToggleStarResult(contactId, user.getStarred());
    }

    public record UpdateContactRequest(
            @JsonProperty("nick_name") String nickName,
            String remark,
            String level,
            @JsonProperty("is_starred") Boolean isStarred,
            String description
    ) {
    }

    public record ToggleStarResult(
            Long id,
            @JsonProperty("is_starred") Boolean isStarred
    ) {
    }

    private ContactView toContactView(WechatUser user) {
        return new ContactView(
                user.getId(),
                user.getUserName(),
                user.getUserType() == null ? null : user.getUserType().name().toLowerCase(Locale.ROOT),
                user.getNickName(),
                user.getAlias(),
                user.getRemark(),
                user.getFriend(),
                user.getLevel() == null ? null : user.getLevel().name(),
                user.getDescription(),
                user.getStarred(),
                user.getLastMsgTime(),
                user.getLastMsgContent(),
                user.getUnreadCount(),
                user.getOwnerWxid(),
                user.getCreatedAt(),
                user.getUpdatedAt()
        );
    }

    private boolean matchesKeyword(WechatUser user, String keyword) {
        if (keyword == null || keyword.isBlank()) {
            return true;
        }
        String k = keyword.toLowerCase(Locale.ROOT);
        return contains(user.getNickName(), k) || contains(user.getRemark(), k) || contains(user.getUserName(), k);
    }

    private boolean matchesLevel(WechatUser user, String level) {
        if (level == null || level.isBlank()) {
            return true;
        }
        return user.getLevel() != null && user.getLevel().name().equalsIgnoreCase(level.trim());
    }

    private boolean contains(String text, String keyword) {
        return text != null && text.toLowerCase(Locale.ROOT).contains(keyword);
    }

    private Comparator<WechatUser> buildComparator(String sortBy, String sortOrder) {
        // Fixed priority order for contacts page:
        // 1) starred first 2) level (A->D) 3) updated time (latest first)
        return Comparator
                .comparing((WechatUser u) -> !Boolean.TRUE.equals(u.getStarred()))
                .thenComparingInt(u -> levelRank(u.getLevel()))
                .thenComparing(WechatUser::getUpdatedAt, Comparator.nullsLast(Comparator.reverseOrder()))
                .thenComparing(WechatUser::getId, Comparator.nullsLast(Comparator.reverseOrder()));
    }

    private int levelRank(UserLevel level) {
        if (level == null) {
            return 99;
        }
        return switch (level) {
            case A -> 0;
            case B -> 1;
            case C -> 2;
            case D -> 3;
        };
    }
}
