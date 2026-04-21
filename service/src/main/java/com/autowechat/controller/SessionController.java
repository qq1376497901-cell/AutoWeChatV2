package com.autowechat.controller;

import com.autowechat.domain.entity.WechatUser;
import com.autowechat.domain.enums.UserLevel;
import com.autowechat.domain.enums.UserType;
import com.autowechat.domain.repository.MessageRepository;
import com.autowechat.domain.repository.WechatUserRepository;
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.persistence.EntityNotFoundException;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/sessions")
public class SessionController {

    private final WechatUserRepository wechatUserRepository;
    private final MessageRepository messageRepository;

    public SessionController(WechatUserRepository wechatUserRepository, MessageRepository messageRepository) {
        this.wechatUserRepository = wechatUserRepository;
        this.messageRepository = messageRepository;
    }

    /**
     * 查询会话列表，支持关键词筛选，并可过滤公众号会话。
     */
    @GetMapping
    public SessionListResult listSessions(
            @RequestParam(required = false) String keyword,
            @RequestParam(name = "exclude_official", defaultValue = "true") boolean excludeOfficial
    ) {
        List<SessionView> items = listSessionsInternal(keyword, excludeOfficial);
        return new SessionListResult(items, items.size());
    }

    /**
     * 同步会话列表快照，并返回本次同步后的会话数据。
     */
    @PostMapping("/sync")
    public SessionSyncResponse syncSessions(
            @RequestParam(name = "exclude_official", defaultValue = "true") boolean excludeOfficial
    ) {
        List<SessionView> sessions = listSessionsInternal(null, excludeOfficial);
        return new SessionSyncResponse(sessions.size(), sessions);
    }

    /**
     * 增量同步近期变更会话，返回变更会话标识与摘要信息。
     */
    @PostMapping("/incremental-sync")
    public IncrementalSyncResponse incrementalSync(
            @RequestParam(name = "exclude_official", defaultValue = "true") boolean excludeOfficial
    ) {
        LocalDateTime threshold = LocalDateTime.now().minusMinutes(10);
        List<Long> updatedSessionIds = wechatUserRepository.findAll().stream()
                .filter(this::isSessionUser)
                .filter(user -> !excludeOfficial || !isOfficialAccountSession(user))
                .filter(user -> isAfter(user.getUpdatedAt(), threshold) || isAfter(user.getLastMsgTime(), threshold))
                .map(WechatUser::getId)
                .toList();

        List<String> updatedUserNames = wechatUserRepository.findAllById(updatedSessionIds).stream()
                .map(WechatUser::getUserName)
                .toList();

        return new IncrementalSyncResponse(
                updatedSessionIds.size(),
                0,
                !updatedSessionIds.isEmpty(),
                updatedSessionIds,
                updatedUserNames
        );
    }

    /**
     * 获取会话 AI 状态统计；支持按 session_id 只查询单个会话。
     */
    @GetMapping("/ai-status")
    public SessionAiStatusListResult sessionAiStatus(
            @RequestParam(name = "session_id", required = false) Long sessionId,
            @RequestParam(required = false) String keyword,
            @RequestParam(name = "exclude_official", defaultValue = "true") boolean excludeOfficial
    ) {
        LocalDateTime now = LocalDateTime.now();
        LocalDateTime todayStart = LocalDate.now().atStartOfDay();
        LocalDateTime yesterdayStart = todayStart.minusDays(1);
        LocalDateTime sevenDaysStart = now.minusDays(7);

        if (sessionId != null) {
            WechatUser user = wechatUserRepository.findById(sessionId)
                    .orElseThrow(() -> new EntityNotFoundException("Session not found"));
            if (!isSessionUser(user)) {
                throw new EntityNotFoundException("Session not found");
            }
            if (excludeOfficial && isOfficialAccountSession(user)) {
                throw new EntityNotFoundException("Session not found");
            }
            return new SessionAiStatusListResult(List.of(buildSessionAiStatus(user, todayStart, yesterdayStart, sevenDaysStart)));
        }

        List<SessionAiStatus> items = wechatUserRepository.findAll().stream()
                .filter(this::isSessionUser)
                .filter(user -> !excludeOfficial || !isOfficialAccountSession(user))
                .filter(user -> matchesKeyword(user, keyword))
                .map(user -> buildSessionAiStatus(user, todayStart, yesterdayStart, sevenDaysStart))
                .toList();
        return new SessionAiStatusListResult(items);
    }

    public record SessionListResult(
            List<SessionView> items,
            long total
    ) {
    }

    public record SessionView(
            Long id,
            @JsonProperty("user_name") String userName,
            @JsonProperty("user_type") String userType,
            @JsonProperty("nick_name") String nickName,
            String remark,
            String level,
            @JsonProperty("last_msg_time") LocalDateTime lastMsgTime,
            @JsonProperty("last_msg_content") String lastMsgContent,
            @JsonProperty("unread_count") Integer unreadCount,
            @JsonProperty("is_starred") Boolean isStarred
    ) {
    }

    public record SessionSyncResponse(
            @JsonProperty("synced_count") int syncedCount,
            List<SessionView> sessions
    ) {
    }

    public record IncrementalSyncResponse(
            @JsonProperty("sessions_updated") int sessionsUpdated,
            @JsonProperty("messages_synced") int messagesSynced,
            @JsonProperty("has_new_messages") boolean hasNewMessages,
            @JsonProperty("updated_session_ids") List<Long> updatedSessionIds,
            @JsonProperty("updated_user_names") List<String> updatedUserNames
    ) {
    }

    public record SessionAiStatusListResult(List<SessionAiStatus> items) {
    }

    public record SessionAiStatus(
            @JsonProperty("session_id") Long sessionId,
            @JsonProperty("has_ai_recommendation") boolean hasAiRecommendation,
            @JsonProperty("chat_stats") SessionChatStats chatStats
    ) {
    }

    public record SessionChatStats(
            @JsonProperty("today_count") long todayCount,
            @JsonProperty("yesterday_count") long yesterdayCount,
            @JsonProperty("last_7days_count") long last7daysCount
    ) {
    }

    private SessionView toSessionView(WechatUser user) {
        return new SessionView(
                user.getId(),
                user.getUserName(),
                user.getUserType() == null ? null : user.getUserType().name().toLowerCase(Locale.ROOT),
                user.getNickName(),
                user.getRemark(),
                user.getLevel() == null ? null : user.getLevel().name(),
                user.getLastMsgTime(),
                user.getLastMsgContent(),
                user.getUnreadCount() == null ? 0 : user.getUnreadCount(),
                Boolean.TRUE.equals(user.getStarred())
        );
    }

    private boolean isSessionUser(WechatUser user) {
        return user.getUserType() == UserType.CONTACT || user.getUserType() == UserType.CHATROOM;
    }

    private boolean isAfter(LocalDateTime time, LocalDateTime threshold) {
        return time != null && threshold != null && time.isAfter(threshold);
    }

    private boolean matchesKeyword(WechatUser user, String keyword) {
        if (keyword == null || keyword.isBlank()) {
            return true;
        }
        String k = keyword.toLowerCase(Locale.ROOT);
        return contains(user.getNickName(), k) || contains(user.getRemark(), k) || contains(user.getUserName(), k);
    }

    private boolean contains(String value, String keyword) {
        return value != null && value.toLowerCase(Locale.ROOT).contains(keyword);
    }

    private SessionAiStatus buildSessionAiStatus(
            WechatUser user,
            LocalDateTime todayStart,
            LocalDateTime yesterdayStart,
            LocalDateTime sevenDaysStart
    ) {
        long todayCount = messageRepository.countByTalkerIdAndMsgTimeAfter(user.getId(), todayStart);
        long yesterdayCount = messageRepository.countByTalkerIdAndMsgTimeAfter(user.getId(), yesterdayStart) - todayCount;
        long last7DaysCount = messageRepository.countByTalkerIdAndMsgTimeAfter(user.getId(), sevenDaysStart);
        SessionChatStats stats = new SessionChatStats(
                Math.max(0, todayCount),
                Math.max(0, yesterdayCount),
                Math.max(0, last7DaysCount)
        );
        boolean hasAiRecommendation = false;
        return new SessionAiStatus(user.getId(), hasAiRecommendation, stats);
    }

    private List<SessionView> listSessionsInternal(String keyword, boolean excludeOfficial) {
        return wechatUserRepository.findAll().stream()
                .filter(this::isSessionUser)
                .filter(user -> !excludeOfficial || !isOfficialAccountSession(user))
                .filter(user -> matchesKeyword(user, keyword))
                .sorted(buildSessionComparator())
                .map(this::toSessionView)
                .toList();
    }

    private Comparator<WechatUser> buildSessionComparator() {
        // Keep sessions aligned with contacts sorting:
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

    private boolean isOfficialAccountSession(WechatUser user) {
        if (user == null || user.getUserType() == UserType.CHATROOM) {
            return false;
        }
        String userName = user.getUserName();
        if (userName == null || userName.isBlank()) {
            return false;
        }
        return !userName.startsWith("wxid_");
    }
}
