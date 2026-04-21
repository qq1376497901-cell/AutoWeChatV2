package com.autowechat.controller;

import com.autowechat.domain.entity.Message;
import com.autowechat.domain.repository.MessageRepository;
import com.autowechat.domain.repository.WechatUserRepository;
import com.fasterxml.jackson.annotation.JsonProperty;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;

@RestController
@RequestMapping("/api/v1/ai/archive")
public class AIArchiveController {

    private static final int DEFAULT_CHUNK_SIZE = 100;
    private static final int MIN_CHUNK_SIZE = 20;
    private static final int MAX_CHUNK_SIZE = 300;
    private static final int DEFAULT_MAX_CHARS = 4000;
    private static final int MIN_MAX_CHARS = 1000;
    private static final int MAX_MAX_CHARS = 12000;
    private static final int DEFAULT_TOP_K = 3;
    private static final int MAX_KEYWORDS = 120;
    private static final Pattern TOKEN_PATTERN = Pattern.compile("[\\u4e00-\\u9fff]{2,8}|[A-Za-z0-9_]{3,}");
    private static final Pattern SPACE_PATTERN = Pattern.compile("\\s+");
    private static final Pattern NON_KEYWORD_PATTERN = Pattern.compile("[^\\u4e00-\\u9fffa-z0-9_]");
    private static final Set<String> STOPWORDS = Set.of("this", "that", "with", "have", "from", "will", "just", "then", "okay", "good", "thanks");

    private final WechatUserRepository wechatUserRepository;
    private final MessageRepository messageRepository;
    private final Map<Long, ArchiveSnapshot> archiveSnapshots = new ConcurrentHashMap<>();

    public AIArchiveController(WechatUserRepository wechatUserRepository, MessageRepository messageRepository) {
        this.wechatUserRepository = wechatUserRepository;
        this.messageRepository = messageRepository;
    }
    /**
     * 全量重建指定会话的归档数据（按当前消息全集重新切片与聚合）。
     */
    @PostMapping("/rebuild")
    public ArchiveBuildResponse rebuild(@RequestBody ArchiveBuildRequest request) {
        return archive(request, false);
    }

    /**
     * 增量归档指定会话的新消息（基于上次归档游标继续处理）。
     */
    @PostMapping("/incremental")
    public ArchiveBuildResponse incremental(@RequestBody ArchiveBuildRequest request) {
        return archive(request, true);
    }

    /**
     * 获取指定会话的最新归档记忆结果。
     */
    @GetMapping("/{talkerId}/memory")
    public ArchiveMemoryResult memory(@PathVariable Long talkerId) {
        ArchiveSnapshot snapshot = archiveSnapshots.get(talkerId);
        if (snapshot == null) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "archive memory not found, rebuild first");
        }
        return new ArchiveMemoryResult(
                talkerId,
                "all",
                snapshot.periodStart(),
                snapshot.periodEnd(),
                snapshot.sourceChunkCount(),
                snapshot.memory()
        );
    }

    /**
     * 获取指定会话的归档关键词列表。
     */
    @GetMapping("/{talkerId}/keywords")
    public ArchiveKeywordsResult keywords(@PathVariable Long talkerId, @RequestParam(defaultValue = "30") int limit) {
        int safeLimit = Math.max(1, Math.min(100, limit));
        ArchiveSnapshot snapshot = archiveSnapshots.get(talkerId);
        if (snapshot == null) {
            return new ArchiveKeywordsResult(talkerId, List.of(), safeLimit);
        }
        List<ArchiveKeywordItem> items = snapshot.keywords().stream().limit(safeLimit).toList();
        return new ArchiveKeywordsResult(talkerId, items, safeLimit);
    }

    /**
     * 根据查询词检索归档上下文片段。
     */
    @PostMapping("/retrieve-context")
    public RetrieveContextResult retrieveContext(@RequestBody ArchiveRetrieveRequest request) {
        if (request == null || request.talkerId() == null) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "talker_id is required");
        }
        ArchiveSnapshot snapshot = archiveSnapshots.get(request.talkerId());
        if (snapshot == null || snapshot.chunkSummaries().isEmpty()) {
            return new RetrieveContextResult(request.talkerId(), request.query(), List.of());
        }

        int topK = request.topK() == null ? DEFAULT_TOP_K : Math.max(1, Math.min(10, request.topK()));
        List<String> queryTokens = extractKeywords(request.query(), 12);
        String queryLower = safeText(request.query()).toLowerCase(Locale.ROOT);

        List<RetrieveContextItem> scored = new ArrayList<>();
        List<ChunkSummary> chunks = snapshot.chunkSummaries();
        for (int idx = 0; idx < chunks.size(); idx++) {
            ChunkSummary chunk = chunks.get(idx);
            String summaryLower = safeText(chunk.summary()).toLowerCase(Locale.ROOT);
            double score = 0.0;
            if (!queryTokens.isEmpty()) {
                for (String token : queryTokens) {
                    if (summaryLower.contains(token)) {
                        score += 2.0;
                    }
                    if (chunk.keywords().stream().anyMatch(k -> k.contains(token) || token.contains(k))) {
                        score += 1.5;
                    }
                }
            }
            if (!queryLower.isBlank() && summaryLower.contains(queryLower)) {
                score += 2.0;
            }
            score += Math.max(0.0, 0.3 - idx * 0.001);

            if (score > 0.0 || queryTokens.isEmpty()) {
                scored.add(new RetrieveContextItem(
                        chunk.chunkId(),
                        Math.round(score * 10000.0) / 10000.0,
                        chunk.startTime(),
                        chunk.endTime(),
                        chunk.summary(),
                        chunk.keywords()
                ));
            }
        }

        List<RetrieveContextItem> items = scored.stream()
                .sorted(Comparator.comparing(RetrieveContextItem::score).reversed())
                .limit(topK)
                .toList();
        return new RetrieveContextResult(request.talkerId(), request.query(), items);
    }

    /**
     * 执行归档核心流程。
     *
     * <p>当 {@code incremental=false} 时按全量消息重建；当 {@code incremental=true} 时仅处理增量消息。
     * 方法会刷新内存归档快照，并返回前端展示所需统计结果。
     */
    private ArchiveBuildResponse archive(ArchiveBuildRequest request, boolean incremental) {
        if (request == null || request.talkerId() == null) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "talker_id is required");
        }
        Long talkerId = request.talkerId();
        if (!wechatUserRepository.existsById(talkerId)) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "talker not found");
        }

        int chunkSize = normalizeChunkSize(request.chunkSize());
        int maxChars = normalizeMaxChars(request.maxChars());

        List<Message> allMessages = messageRepository.findByTalkerIdOrderByMsgTimeAscIdAsc(talkerId);
        if (allMessages.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "no messages to archive");
        }

        // 判断本次执行全量重建还是增量归档。
        ArchiveSnapshot previous = archiveSnapshots.get(talkerId);
        boolean fullArchive = !incremental || previous == null || previous.lastMessageId() == null;
        List<Message> targetMessages;
        if (fullArchive) {
            targetMessages = allMessages;
        } else {
            Long lastMessageId = previous.lastMessageId();
            targetMessages = allMessages.stream()
                    .filter(m -> m.getId() != null && m.getId() > lastMessageId)
                    .toList();
        }

        if (targetMessages.isEmpty()) {
            return new ArchiveBuildResponse(talkerId, 0, 0, 0, 0, false);
        }

        // allChunks 用于完整快照构建；newChunks 仅用于本次新增处理量统计。
        List<List<Message>> newChunks = splitMessages(targetMessages, chunkSize, maxChars);
        List<List<Message>> allChunks = splitMessages(allMessages, chunkSize, maxChars);
        List<ChunkSummary> allChunkSummaries = summarizeChunks(allChunks);
        List<ArchiveKeywordItem> keywords = buildKeywords(allChunkSummaries);
        Map<String, Object> memory = buildMemory(allMessages, allChunkSummaries, keywords);

        Message last = allMessages.get(allMessages.size() - 1);
        ArchiveSnapshot snapshot = new ArchiveSnapshot(
                last.getId(),
                allMessages.get(0).getMsgTime(),
                last.getMsgTime(),
                allChunks.size(),
                memory,
                keywords,
                allChunkSummaries
        );
        archiveSnapshots.put(talkerId, snapshot);

        return new ArchiveBuildResponse(
                talkerId,
                targetMessages.size(),
                newChunks.size(),
                1,
                keywords.size(),
                false
        );
    }

    private List<List<Message>> splitMessages(List<Message> messages, int chunkSize, int maxChars) {
        List<List<Message>> chunks = new ArrayList<>();
        List<Message> current = new ArrayList<>();
        int currentChars = 0;
        for (Message message : messages) {
            int contentLen = safeText(message.getContent()).length();
            boolean exceed = !current.isEmpty()
                    && (current.size() + 1 > chunkSize || currentChars + contentLen > maxChars);
            if (exceed) {
                chunks.add(current);
                current = new ArrayList<>();
                currentChars = 0;
            }
            current.add(message);
            currentChars += contentLen;
        }
        if (!current.isEmpty()) {
            chunks.add(current);
        }
        return chunks;
    }

    private List<ChunkSummary> summarizeChunks(List<List<Message>> chunks) {
        List<ChunkSummary> summaries = new ArrayList<>();
        for (int i = 0; i < chunks.size(); i++) {
            List<Message> chunk = chunks.get(i);
            if (chunk.isEmpty()) {
                continue;
            }
            LocalDateTime start = chunk.get(0).getMsgTime();
            LocalDateTime end = chunk.get(chunk.size() - 1).getMsgTime();
            String first = "";
            String last = "";
            StringBuilder joined = new StringBuilder();
            for (Message msg : chunk) {
                String text = safeText(msg.getContent());
                if (!text.isBlank() && first.isBlank()) {
                    first = text;
                }
                if (!text.isBlank()) {
                    last = text;
                }
                if (!text.isBlank()) {
                    joined.append(text).append('\n');
                }
            }
            if (first.isBlank()) {
                first = "no obvious opener";
            }
            if (last.isBlank()) {
                last = "no obvious close";
            }
            String summary = "Starts around '" + trimText(first, 50) + "', ends around '" + trimText(last, 50) + "'.";
            List<String> keywords = extractKeywords(joined.toString(), 10);
            summaries.add(new ChunkSummary(i + 1, start, end, summary, keywords));
        }
        return summaries;
    }

    private List<ArchiveKeywordItem> buildKeywords(List<ChunkSummary> chunkSummaries) {
        Map<String, KeywordAccumulator> aggregate = new HashMap<>();
        for (ChunkSummary chunk : chunkSummaries) {
            for (String keyword : chunk.keywords()) {
                String normalized = normalizeKeyword(keyword);
                if (normalized.isBlank()) {
                    continue;
                }
                KeywordAccumulator acc = aggregate.computeIfAbsent(
                        normalized,
                        key -> new KeywordAccumulator(keyword, normalized, 0.0, chunk.endTime())
                );
                acc.weight += 1.0;
                if (acc.lastSeenAt == null || (chunk.endTime() != null && chunk.endTime().isAfter(acc.lastSeenAt))) {
                    acc.lastSeenAt = chunk.endTime();
                }
            }
        }

        return aggregate.values().stream()
                .sorted(Comparator.comparing((KeywordAccumulator k) -> k.weight).reversed()
                        .thenComparing(k -> k.lastSeenAt, Comparator.nullsLast(Comparator.reverseOrder())))
                .limit(MAX_KEYWORDS)
                .map(k -> new ArchiveKeywordItem(k.keyword, k.normalizedKeyword, k.weight, k.lastSeenAt))
                .toList();
    }

    private Map<String, Object> buildMemory(
            List<Message> messages,
            List<ChunkSummary> chunkSummaries,
            List<ArchiveKeywordItem> keywords
    ) {
        Map<String, Object> memory = new LinkedHashMap<>();
        String state = messages.size() >= 200 ? "active" : (messages.size() >= 50 ? "warming" : "new");
        memory.put("relationship_state", state);
        memory.put("ongoing_topics", keywords.stream().limit(6).map(ArchiveKeywordItem::keyword).toList());
        memory.put("open_loops", List.of());
        memory.put("preferences", List.of());
        memory.put("highlights", chunkSummaries.stream().skip(Math.max(0, chunkSummaries.size() - 5)).map(ChunkSummary::summary).toList());
        return memory;
    }

    private List<String> extractKeywords(String text, int limit) {
        String value = safeText(text);
        if (value.isBlank()) {
            return List.of();
        }
        Map<String, Integer> counts = new HashMap<>();
        Matcher matcher = TOKEN_PATTERN.matcher(value);
        while (matcher.find()) {
            String normalized = normalizeKeyword(matcher.group());
            if (normalized.isBlank() || STOPWORDS.contains(normalized)) {
                continue;
            }
            counts.merge(normalized, 1, Integer::sum);
        }
        return counts.entrySet().stream()
                .sorted(Map.Entry.<String, Integer>comparingByValue().reversed())
                .limit(limit)
                .map(Map.Entry::getKey)
                .toList();
    }

    private String normalizeKeyword(String keyword) {
        String value = safeText(keyword).toLowerCase(Locale.ROOT);
        value = SPACE_PATTERN.matcher(value).replaceAll("");
        value = NON_KEYWORD_PATTERN.matcher(value).replaceAll("");
        if (value.length() < 2) {
            return "";
        }
        return value;
    }

    private String safeText(String value) {
        return value == null ? "" : value.trim();
    }

    private String trimText(String value, int maxLength) {
        String text = safeText(value);
        if (text.length() <= maxLength) {
            return text;
        }
        return text.substring(0, maxLength);
    }

    private int normalizeChunkSize(Integer chunkSize) {
        if (chunkSize == null) {
            return DEFAULT_CHUNK_SIZE;
        }
        return Math.max(MIN_CHUNK_SIZE, Math.min(MAX_CHUNK_SIZE, chunkSize));
    }

    private int normalizeMaxChars(Integer maxChars) {
        if (maxChars == null) {
            return DEFAULT_MAX_CHARS;
        }
        return Math.max(MIN_MAX_CHARS, Math.min(MAX_MAX_CHARS, maxChars));
    }

    public record ArchiveBuildRequest(
            @JsonProperty("talker_id") Long talkerId,
            @JsonProperty("chunk_size") Integer chunkSize,
            @JsonProperty("max_chars") Integer maxChars,
            Boolean force
    ) {
    }

    public record ArchiveBuildResponse(
            @JsonProperty("talker_id") Long talkerId,
            @JsonProperty("processed_messages") int processedMessages,
            @JsonProperty("chunks_created") int chunksCreated,
            @JsonProperty("memories_created") int memoriesCreated,
            @JsonProperty("keywords_upserted") int keywordsUpserted,
            @JsonProperty("used_ai") boolean usedAi
    ) {
    }

    public record ArchiveMemoryResult(
            @JsonProperty("talker_id") Long talkerId,
            @JsonProperty("period_type") String periodType,
            @JsonProperty("period_start") LocalDateTime periodStart,
            @JsonProperty("period_end") LocalDateTime periodEnd,
            @JsonProperty("source_chunk_count") int sourceChunkCount,
            Map<String, Object> memory
    ) {
    }

    public record ArchiveKeywordsResult(
            @JsonProperty("talker_id") Long talkerId,
            List<ArchiveKeywordItem> items,
            int limit
    ) {
    }

    public record ArchiveKeywordItem(
            String keyword,
            @JsonProperty("normalized_keyword") String normalizedKeyword,
            double weight,
            @JsonProperty("last_seen_at") LocalDateTime lastSeenAt
    ) {
    }

    public record ArchiveRetrieveRequest(
            @JsonProperty("talker_id") Long talkerId,
            String query,
            @JsonProperty("top_k") Integer topK
    ) {
    }

    public record RetrieveContextResult(
            @JsonProperty("talker_id") Long talkerId,
            String query,
            List<RetrieveContextItem> items
    ) {
    }

    public record RetrieveContextItem(
            @JsonProperty("chunk_id") int chunkId,
            double score,
            @JsonProperty("start_time") LocalDateTime startTime,
            @JsonProperty("end_time") LocalDateTime endTime,
            String summary,
            List<String> keywords
    ) {
    }

    private record ArchiveSnapshot(
            Long lastMessageId,
            LocalDateTime periodStart,
            LocalDateTime periodEnd,
            int sourceChunkCount,
            Map<String, Object> memory,
            List<ArchiveKeywordItem> keywords,
            List<ChunkSummary> chunkSummaries
    ) {
    }

    private record ChunkSummary(
            int chunkId,
            LocalDateTime startTime,
            LocalDateTime endTime,
            String summary,
            List<String> keywords
    ) {
    }

    private static final class KeywordAccumulator {
        private final String keyword;
        private final String normalizedKeyword;
        private double weight;
        private LocalDateTime lastSeenAt;

        private KeywordAccumulator(String keyword, String normalizedKeyword, double weight, LocalDateTime lastSeenAt) {
            this.keyword = keyword;
            this.normalizedKeyword = normalizedKeyword;
            this.weight = weight;
            this.lastSeenAt = lastSeenAt;
        }
    }
}


