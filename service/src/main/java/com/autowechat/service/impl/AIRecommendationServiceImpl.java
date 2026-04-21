package com.autowechat.service.impl;

import com.autowechat.domain.entity.AIConfig;
import com.autowechat.domain.entity.AIPersona;
import com.autowechat.domain.entity.AIPersonaProfile;
import com.autowechat.domain.entity.AIRecommendation;
import com.autowechat.domain.entity.AIRecommendationMode;
import com.autowechat.domain.entity.AIRecommendationUsage;
import com.autowechat.domain.entity.Message;
import com.autowechat.domain.repository.AIConfigRepository;
import com.autowechat.domain.repository.AIPersonaProfileRepository;
import com.autowechat.domain.repository.AIPersonaRepository;
import com.autowechat.domain.repository.AIRecommendationModeRepository;
import com.autowechat.domain.repository.AIRecommendationRepository;
import com.autowechat.domain.repository.AIRecommendationUsageRepository;
import com.autowechat.domain.repository.MessageRepository;
import com.autowechat.domain.repository.WechatUserRepository;
import com.autowechat.dto.ai.AcceptRecommendationRequest;
import com.autowechat.dto.ai.AcceptRecommendationResponse;
import com.autowechat.dto.ai.ChatStatsResponse;
import com.autowechat.dto.ai.FollowupReminderItem;
import com.autowechat.dto.ai.FollowupRemindersResponse;
import com.autowechat.dto.ai.OverviewStatsResponse;
import com.autowechat.dto.ai.RecommendationCandidate;
import com.autowechat.dto.ai.RecommendationModeResponse;
import com.autowechat.dto.ai.RecommendationModeUpdateRequest;
import com.autowechat.dto.ai.RecommendationRequest;
import com.autowechat.dto.ai.RecommendationResponse;
import com.autowechat.service.AIChatCallService;
import com.autowechat.service.AIRecommendationService;
import com.autowechat.support.ProfileSummaryHelper;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.persistence.EntityNotFoundException;
import jakarta.transaction.Transactional;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;

@Service
public class AIRecommendationServiceImpl implements AIRecommendationService {
    private static final Logger log = LoggerFactory.getLogger(AIRecommendationServiceImpl.class);

    private final WechatUserRepository wechatUserRepository;
    private final MessageRepository messageRepository;
    private final AIConfigRepository aiConfigRepository;
    private final AIPersonaRepository aiPersonaRepository;
    private final AIPersonaProfileRepository aiPersonaProfileRepository;
    private final AIRecommendationRepository aiRecommendationRepository;
    private final AIRecommendationUsageRepository aiRecommendationUsageRepository;
    private final AIRecommendationModeRepository aiRecommendationModeRepository;
    private final AIChatCallService aiChatCallService;
    private final ObjectMapper objectMapper = new ObjectMapper();

    public AIRecommendationServiceImpl(
            WechatUserRepository wechatUserRepository,
            MessageRepository messageRepository,
            AIConfigRepository aiConfigRepository,
            AIPersonaRepository aiPersonaRepository,
            AIPersonaProfileRepository aiPersonaProfileRepository,
            AIRecommendationRepository aiRecommendationRepository,
            AIRecommendationUsageRepository aiRecommendationUsageRepository,
            AIRecommendationModeRepository aiRecommendationModeRepository,
            AIChatCallService aiChatCallService
    ) {
        this.wechatUserRepository = wechatUserRepository;
        this.messageRepository = messageRepository;
        this.aiConfigRepository = aiConfigRepository;
        this.aiPersonaRepository = aiPersonaRepository;
        this.aiPersonaProfileRepository = aiPersonaProfileRepository;
        this.aiRecommendationRepository = aiRecommendationRepository;
        this.aiRecommendationUsageRepository = aiRecommendationUsageRepository;
        this.aiRecommendationModeRepository = aiRecommendationModeRepository;
        this.aiChatCallService = aiChatCallService;
    }

    @Override
    @Transactional
    public RecommendationResponse generate(RecommendationRequest request) {
        Long contactId = request.contactId();
        if (!wechatUserRepository.existsById(contactId)) {
            throw new EntityNotFoundException("Contact not found");
        }
        int contextCount = request.contextCount() == null ? 10 : Math.max(1, Math.min(30, request.contextCount()));
        int candidateCount = request.candidateCount() == null ? 3 : Math.max(1, Math.min(5, request.candidateCount()));
        List<Message> recent = messageRepository.findByTalkerIdOrderByMsgTimeDescIdDesc(contactId, PageRequest.of(0, contextCount));
        if (recent.isEmpty()) {
            throw new IllegalArgumentException("No recent messages found, please sync first");
        }
        Collections.reverse(recent);
        Message latest = recent.get(recent.size() - 1);

        AIPersona persona = aiPersonaRepository.findFirstByIsActiveTrueOrderByUpdatedAtDescIdDesc().orElse(null);
        AIPersonaProfile profile = persona == null ? null
                : aiPersonaProfileRepository.findFirstByPersonaIdAndContactIdOrderByUpdatedAtDescIdDesc(persona.getId(), contactId)
                        .or(() -> aiPersonaProfileRepository.findFirstByPersonaIdAndContactIdIsNullOrderByUpdatedAtDescIdDesc(persona.getId()))
                        .orElse(null);
        Map<String, Object> profileSummary = profile == null ? Map.of() : ProfileSummaryHelper.normalizeSummaryV2(profile.getSummaryJson());

        AIConfig activeConfig = aiConfigRepository.findFirstByIsActiveTrueOrderByUpdatedAtDescIdDesc().orElse(null);
        List<String> generated = generateBySpringAi(recent, request, candidateCount, persona, profileSummary, activeConfig);
        if (generated.isEmpty()) {
            generated = fallback(candidateCount);
        }

        String model = activeConfig == null || activeConfig.getModel() == null || activeConfig.getModel().isBlank()
                ? "fallback-template"
                : activeConfig.getModel();
        List<Long> ids = new ArrayList<>();
        for (String text : generated) {
            AIRecommendation row = new AIRecommendation();
            row.setMessageId(latest.getId());
            row.setUserId(contactId);
            row.setRecommendation(text);
            row.setModel(model);
            row.setProvider("spring-ai");
            row.setStyle(request.style());
            row.setAccepted(false);
            row.setCreatedAt(LocalDateTime.now());
            ids.add(aiRecommendationRepository.save(row).getId());
        }
        List<RecommendationCandidate> candidates = new ArrayList<>();
        for (int i = 0; i < generated.size(); i++) {
            candidates.add(new RecommendationCandidate(ids.get(i), generated.get(i), null, null, null, null));
        }
        RecommendationModeResponse mode = resolveMode(request.contactId());
        return new RecommendationResponse(generated, candidates, mode.mode(), !"recommend".equals(mode.mode()), false, model,
                Map.of("prompt_tokens", 0, "completion_tokens", 0), ids);
    }

    @Override
    @Transactional
    public AcceptRecommendationResponse accept(Long recommendationId, AcceptRecommendationRequest request) {
        AIRecommendation recommendation = aiRecommendationRepository.findById(recommendationId)
                .orElseThrow(() -> new EntityNotFoundException("Recommendation not found"));
        recommendation.setAccepted(true);
        aiRecommendationRepository.save(recommendation);
        AIRecommendationUsage usage = new AIRecommendationUsage();
        usage.setUserId(recommendation.getUserId());
        usage.setMessageId(recommendation.getMessageId());
        usage.setRecommendations(aiRecommendationRepository.findByUserIdAndMessageIdOrderByIdAsc(
                recommendation.getUserId(), recommendation.getMessageId()).stream().map(AIRecommendation::getRecommendation).toList());
        usage.setSelectedIndex(request.selectedIndex() == null ? 0 : request.selectedIndex());
        usage.setAccepted(true);
        usage.setGeneratedAt(LocalDateTime.now());
        usage.setAcceptedAt(LocalDateTime.now());
        aiRecommendationUsageRepository.save(usage);
        return new AcceptRecommendationResponse(true, recommendationId);
    }

    @Override
    @Transactional
    public RecommendationModeResponse setMode(RecommendationModeUpdateRequest request) {
        AIRecommendationMode mode = request.contactId() == null
                ? aiRecommendationModeRepository.findFirstByContactIdIsNullOrderByUpdatedAtDescIdDesc().orElse(new AIRecommendationMode())
                : aiRecommendationModeRepository.findFirstByContactIdOrderByUpdatedAtDescIdDesc(request.contactId()).orElse(new AIRecommendationMode());
        mode.setContactId(request.contactId());
        mode.setMode(request.mode());
        mode.setEnabled(request.enabled() == null || request.enabled());
        mode.setConfidenceThreshold(request.confidenceThreshold() == null ? 0.85 : request.confidenceThreshold());
        mode.setCooldownSeconds(request.cooldownSeconds() == null ? 120 : request.cooldownSeconds());
        mode.setAllowAutoSend(request.allowAutoSend() != null && request.allowAutoSend());
        mode.setUpdatedAt(LocalDateTime.now());
        if (mode.getCreatedAt() == null) {
            mode.setCreatedAt(LocalDateTime.now());
        }
        AIRecommendationMode saved = aiRecommendationModeRepository.save(mode);
        return new RecommendationModeResponse(saved.getContactId(), saved.getMode(), saved.getEnabled(), saved.getConfidenceThreshold(),
                saved.getCooldownSeconds(), saved.getAllowAutoSend(), saved.getContactId() == null ? "global" : "contact");
    }

    @Override
    public RecommendationModeResponse getMode(Long contactId) {
        return resolveMode(contactId);
    }

    @Override
    public ChatStatsResponse getChatStats(Long contactId, String timeRange) {
        LocalDateTime start = "1day".equals(timeRange) ? LocalDateTime.now().minusDays(1) : LocalDateTime.now().minusDays(7);
        int total = (int) messageRepository.countByTalkerIdAndMsgTimeAfter(contactId, start);
        int self = (int) messageRepository.countByTalkerIdAndIsSelfAndMsgTimeAfter(contactId, true, start);
        int other = (int) messageRepository.countByTalkerIdAndIsSelfAndMsgTimeAfter(contactId, false, start);
        return new ChatStatsResponse(total > 0 ? 1 : 0, total, self, other, List.of());
    }

    @Override
    public OverviewStatsResponse getOverviewStats() {
        LocalDateTime today = LocalDateTime.now().toLocalDate().atStartOfDay();
        return new OverviewStatsResponse((int) messageRepository.countDistinctTalkersAfter(today),
                (int) aiRecommendationUsageRepository.countByAcceptedAtAfter(today), 0);
    }

    @Override
    public FollowupRemindersResponse getFollowupReminders() {
        LocalDateTime before = LocalDateTime.now().minusDays(3);
        List<FollowupReminderItem> items = wechatUserRepository.findFollowupCandidates(before).stream().limit(20)
                .map(u -> new FollowupReminderItem(u.getId(), u.getNickName(), u.getLastMsgTime(), "超过3天未跟进", "建议轻量问候")).toList();
        return new FollowupRemindersResponse(items);
    }

    private RecommendationModeResponse resolveMode(Long contactId) {
        AIRecommendationMode mode = contactId == null
                ? aiRecommendationModeRepository.findFirstByContactIdIsNullOrderByUpdatedAtDescIdDesc().orElse(null)
                : aiRecommendationModeRepository.findFirstByContactIdOrderByUpdatedAtDescIdDesc(contactId).orElse(null);
        if (mode == null) {
            return new RecommendationModeResponse(contactId, "recommend", true, 0.85, 120, false, "default");
        }
        return new RecommendationModeResponse(contactId, mode.getMode(), mode.getEnabled(), mode.getConfidenceThreshold(),
                mode.getCooldownSeconds(), mode.getAllowAutoSend(), contactId == null ? "global" : "contact");
    }

    private List<String> generateBySpringAi(
            List<Message> recent,
            RecommendationRequest request,
            int candidateCount,
            AIPersona persona,
            Map<String, Object> profileSummary,
            AIConfig activeConfig
    ) {
        String prompt = "按聊天语气生成" + candidateCount + "条可直接发送的回复，返回JSON字段recommendations。";
        StringBuilder user = new StringBuilder("消息上下文：\n");
        for (Message m : recent) {
            user.append(Boolean.TRUE.equals(m.getSelf()) ? "ME: " : "OTHER: ").append(m.getContent()).append('\n');
        }
        if (persona != null) {
            prompt += "\n人格：" + persona.getName() + "，" + persona.getDescription();
        }
        if (!profileSummary.isEmpty()) {
            prompt += "\n画像约束：" + profileSummary;
        }

        Map<String, Object> requestBody = new LinkedHashMap<>();
        requestBody.put("candidate_count", candidateCount);
        requestBody.put("style", request.style());
        requestBody.put("custom_prompt", request.customPrompt());
        requestBody.put("context_count", recent.size());
        requestBody.put("messages", recent.stream().map(m -> Map.of(
                "self", Boolean.TRUE.equals(m.getSelf()),
                "content", m.getContent() == null ? "" : m.getContent()
        )).toList());
        requestBody.put("profile_summary", profileSummary);

        AIChatCallService.AIChatCallResult callResult = aiChatCallService.call(
                new AIChatCallService.AIChatCallRequest(
                        "recommendations.generate",
                        activeConfig == null ? null : activeConfig.getId(),
                        activeConfig == null || activeConfig.getProvider() == null ? "spring-ai" : activeConfig.getProvider().name().toLowerCase(),
                        activeConfig == null ? null : activeConfig.getModel(),
                        activeConfig == null ? null : activeConfig.getBaseUrl(),
                        activeConfig == null ? null : activeConfig.getApiKey(),
                        prompt,
                        user.toString(),
                        activeConfig == null ? null : activeConfig.getTemperature(),
                        activeConfig == null ? null : activeConfig.getMaxTokens(),
                        activeConfig == null ? null : activeConfig.getTimeout(),
                        requestBody
                )
        );
        if (!callResult.success() || callResult.content() == null || callResult.content().isBlank()) {
            log.error(
                    "AI recommendation generation fallback: traceId={}, contactId={}, scene={}, error={}",
                    callResult.traceId(),
                    request.contactId(),
                    "recommendations.generate",
                    callResult.errorMessage()
            );
            return List.of();
        }
        return parse(callResult.content(), candidateCount);
    }

    private List<String> parse(String content, int count) {
        if (content == null || content.isBlank()) {
            return List.of();
        }
        try {
            JsonNode root = objectMapper.readTree(content);
            JsonNode arr = root.path("recommendations");
            if (arr.isArray()) {
                List<String> values = new ArrayList<>();
                for (JsonNode node : arr) {
                    if (!node.asText("").isBlank()) {
                        values.add(node.asText().trim());
                    }
                    if (values.size() >= count) {
                        break;
                    }
                }
                return values;
            }
        } catch (Exception ex) {
            log.error("Failed to parse AI response content as JSON recommendations", ex);
        }
        List<String> values = new ArrayList<>();
        Matcher matcher = Pattern.compile("^\\s*[-*\\d.)、\\s]*(.+)$", Pattern.MULTILINE).matcher(content);
        while (matcher.find() && values.size() < count) {
            String text = matcher.group(1).trim();
            if (!text.isBlank()) {
                values.add(text);
            }
        }
        return values;
    }

    private List<String> fallback(int count) {
        List<String> base = List.of("收到，我先处理一下马上回你。", "明白，我先确认细节后反馈。", "好的，我这边先跟进。");
        return base.subList(0, Math.min(count, base.size()));
    }
}
