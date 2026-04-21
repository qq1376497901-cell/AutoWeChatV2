package com.autowechat.service.impl;

import com.autowechat.domain.entity.AIPersona;
import com.autowechat.domain.entity.AIPersonaCorrection;
import com.autowechat.domain.entity.AIPersonaProfile;
import com.autowechat.domain.entity.Message;
import com.autowechat.domain.repository.AIPersonaCorrectionRepository;
import com.autowechat.domain.repository.AIPersonaProfileRepository;
import com.autowechat.domain.repository.AIPersonaRepository;
import com.autowechat.domain.repository.MessageRepository;
import com.autowechat.domain.repository.WechatUserRepository;
import com.autowechat.dto.ai.AIPersonaCorrectionRequest;
import com.autowechat.dto.ai.AIPersonaCorrectionResponse;
import com.autowechat.dto.ai.AIPersonaCreateRequest;
import com.autowechat.dto.ai.AIPersonaListResponse;
import com.autowechat.dto.ai.AIPersonaProfileResponse;
import com.autowechat.dto.ai.AIPersonaResponse;
import com.autowechat.dto.ai.AIPersonaTrainRequest;
import com.autowechat.dto.ai.AIPersonaTrainResponse;
import com.autowechat.dto.ai.AIPersonaUpdateRequest;
import com.autowechat.service.AIPersonaService;
import com.autowechat.support.ProfileSummaryHelper;
import jakarta.persistence.EntityNotFoundException;
import jakarta.transaction.Transactional;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;

@Service
public class AIPersonaServiceImpl implements AIPersonaService {

    private final AIPersonaRepository aiPersonaRepository;
    private final AIPersonaProfileRepository aiPersonaProfileRepository;
    private final AIPersonaCorrectionRepository aiPersonaCorrectionRepository;
    private final MessageRepository messageRepository;
    private final WechatUserRepository wechatUserRepository;

    public AIPersonaServiceImpl(
            AIPersonaRepository aiPersonaRepository,
            AIPersonaProfileRepository aiPersonaProfileRepository,
            AIPersonaCorrectionRepository aiPersonaCorrectionRepository,
            MessageRepository messageRepository,
            WechatUserRepository wechatUserRepository
    ) {
        this.aiPersonaRepository = aiPersonaRepository;
        this.aiPersonaProfileRepository = aiPersonaProfileRepository;
        this.aiPersonaCorrectionRepository = aiPersonaCorrectionRepository;
        this.messageRepository = messageRepository;
        this.wechatUserRepository = wechatUserRepository;
    }

    @Override
    public AIPersonaListResponse list() {
        ensureDefaultPersonas();
        List<AIPersonaResponse> presets = new ArrayList<>();
        List<AIPersonaResponse> customs = new ArrayList<>();
        for (AIPersona persona : aiPersonaRepository.findAllByOrderByIsPresetDescCreatedAtAsc()) {
            if (Boolean.TRUE.equals(persona.getPreset())) {
                presets.add(toResponse(persona));
            } else {
                customs.add(toResponse(persona));
            }
        }
        return new AIPersonaListResponse(presets, customs);
    }

    @Override
    @Transactional
    public AIPersonaResponse create(AIPersonaCreateRequest request) {
        AIPersona persona = new AIPersona();
        persona.setName(request.name());
        persona.setIcon(request.icon() == null ? "🤖" : request.icon());
        persona.setDescription(request.description());
        persona.setToneExamples(request.toneExamples() == null ? List.of() : request.toneExamples());
        persona.setDoList(request.doList() == null ? List.of() : request.doList());
        persona.setDontList(request.dontList() == null ? List.of() : request.dontList());
        persona.setPreset(false);
        persona.setActive(false);
        persona.setCreatedAt(LocalDateTime.now());
        persona.setUpdatedAt(LocalDateTime.now());
        return toResponse(aiPersonaRepository.save(persona));
    }

    @Override
    @Transactional
    public AIPersonaResponse update(Long personaId, AIPersonaUpdateRequest request) {
        AIPersona persona = requirePersona(personaId);
        if (request.name() != null) persona.setName(request.name());
        if (request.icon() != null) persona.setIcon(request.icon());
        if (request.description() != null) persona.setDescription(request.description());
        if (request.toneExamples() != null) persona.setToneExamples(request.toneExamples());
        if (request.doList() != null) persona.setDoList(request.doList());
        if (request.dontList() != null) persona.setDontList(request.dontList());
        persona.setUpdatedAt(LocalDateTime.now());
        return toResponse(aiPersonaRepository.save(persona));
    }

    @Override
    @Transactional
    public void delete(Long personaId) {
        AIPersona persona = requirePersona(personaId);
        if (Boolean.TRUE.equals(persona.getPreset())) {
            throw new IllegalArgumentException("Preset persona cannot be deleted");
        }
        aiPersonaRepository.delete(persona);
    }

    @Override
    @Transactional
    public void activate(Long personaId) {
        requirePersona(personaId);
        aiPersonaRepository.deactivateAll();
        AIPersona persona = requirePersona(personaId);
        persona.setActive(true);
        persona.setUpdatedAt(LocalDateTime.now());
        aiPersonaRepository.save(persona);
    }

    @Override
    @Transactional
    public AIPersonaTrainResponse train(Long personaId, AIPersonaTrainRequest request) {
        AIPersona persona = requirePersona(personaId);
        Long contactId = request.contactId();
        if (contactId != null && !wechatUserRepository.existsById(contactId)) {
            throw new EntityNotFoundException("Contact not found");
        }
        int maxMessages = request.maxMessages() == null ? 5000 : request.maxMessages();
        int minReplyLength = request.minReplyLength() == null ? 2 : request.minReplyLength();
        boolean rebuild = request.rebuild() == null || request.rebuild();

        AIPersonaProfile existing = getProfileEntity(personaId, contactId);
        Long lastMessageId = 0L;
        List<Message> rows;
        if (!rebuild && existing != null) {
            Map<String, Object> normalized = ProfileSummaryHelper.normalizeSummaryV2(existing.getSummaryJson());
            Map<String, Object> evidence = ProfileSummaryHelper.asMap(normalized.get("evidence"));
            lastMessageId = (long) ProfileSummaryHelper.asInt(evidence.get("last_message_id"), 0);
            rows = messageRepository.findIncrementalMessagesForTraining(contactId, lastMessageId, PageRequest.of(0, maxMessages));
        } else {
            rows = messageRepository.findMessagesForTraining(contactId, scopeStart(request.scope()), PageRequest.of(0, maxMessages));
        }

        List<Message> selfRows = rows.stream()
                .filter(m -> Boolean.TRUE.equals(m.getSelf()))
                .filter(m -> m.getContent() != null && m.getContent().trim().length() >= minReplyLength)
                .toList();
        Long newLastMessageId = rows.stream().map(Message::getId).max(Long::compareTo).orElse(lastMessageId);
        Map<String, Object> incoming = buildSummaryV2(persona, contactId, rows, selfRows, newLastMessageId);

        Map<String, Object> finalSummary = incoming;
        List<String> conflicts = List.of();
        if (!rebuild && existing != null) {
            Map<String, Object> old = ProfileSummaryHelper.normalizeSummaryV2(existing.getSummaryJson());
            finalSummary = mergeSummary(old, incoming);
            conflicts = ProfileSummaryHelper.asStringList(finalSummary.get("conflict_candidates"));
        }

        AIPersonaProfile profile = existing == null ? new AIPersonaProfile() : existing;
        profile.setPersonaId(personaId);
        profile.setContactId(contactId);
        profile.setSummaryJson(finalSummary);
        profile.setProfileVersion(existing == null ? 1 : existing.getProfileVersion() + 1);
        profile.setSourceMessageCount(selfRows.size());
        profile.setSamplePairs(Math.max(0, selfRows.size() - 1));
        if (existing == null) profile.setCreatedAt(LocalDateTime.now());
        profile.setUpdatedAt(LocalDateTime.now());
        AIPersonaProfile saved = aiPersonaProfileRepository.save(profile);

        return new AIPersonaTrainResponse(true, personaId, saved.getProfileVersion(), selfRows.size(),
                saved.getSamplePairs(), !rebuild, newLastMessageId, conflicts, 0, saved.getUpdatedAt());
    }

    @Override
    @Transactional
    public AIPersonaCorrectionResponse addCorrection(Long personaId, AIPersonaCorrectionRequest request) {
        AIPersona persona = requirePersona(personaId);
        Long contactId = request.contactId();
        AIPersonaProfile profile = getProfileEntity(personaId, contactId);
        if (profile == null) {
            profile = new AIPersonaProfile();
            profile.setPersonaId(personaId);
            profile.setContactId(contactId);
            profile.setSummaryJson(ProfileSummaryHelper.emptySummaryV2(persona.getName(), contactId));
            profile.setProfileVersion(1);
            profile.setSourceMessageCount(0);
            profile.setSamplePairs(0);
            profile.setCreatedAt(LocalDateTime.now());
        }

        AIPersonaCorrection correction = new AIPersonaCorrection();
        correction.setPersonaId(personaId);
        correction.setContactId(contactId);
        correction.setScope(request.scope() == null ? "persona" : request.scope());
        correction.setFieldPath(request.fieldPath());
        correction.setOldValueJson(wrapObject(request.oldValue()));
        correction.setNewValueJson(wrapObject(request.newValue()));
        correction.setSourceText(request.sourceText());
        correction.setCreatedAt(LocalDateTime.now());
        aiPersonaCorrectionRepository.save(correction);

        Map<String, Object> summary = ProfileSummaryHelper.applyCorrection(profile.getSummaryJson(), request.fieldPath(), request.newValue());
        List<Map<String, Object>> corrections = ProfileSummaryHelper.asObjectList(summary.get("corrections"));
        Map<String, Object> correctionItem = new HashMap<>();
        correctionItem.put("scope", correction.getScope());
        correctionItem.put("field_path", correction.getFieldPath());
        correctionItem.put("new_value", request.newValue());
        correctionItem.put("source_text", correction.getSourceText());
        corrections.add(0, correctionItem);
        summary.put("corrections", corrections.stream().limit(20).toList());
        profile.setSummaryJson(summary);
        profile.setProfileVersion(profile.getProfileVersion() + 1);
        profile.setUpdatedAt(LocalDateTime.now());
        AIPersonaProfile saved = aiPersonaProfileRepository.save(profile);

        return new AIPersonaCorrectionResponse(true, personaId, contactId, saved.getProfileVersion(),
                corrections.size(), correctionItem, saved.getUpdatedAt());
    }

    @Override
    public AIPersonaProfileResponse getProfile(Long personaId, Long contactId) {
        AIPersonaProfile profile = getProfileEntity(personaId, contactId);
        if (profile == null) throw new EntityNotFoundException("Persona profile not found");
        return new AIPersonaProfileResponse(profile.getPersonaId(), profile.getContactId(), profile.getProfileVersion(),
                profile.getSummaryJson(), profile.getSourceMessageCount(), profile.getSamplePairs(), profile.getUpdatedAt());
    }

    @Override
    @Transactional
    public void deleteProfile(Long personaId, Long contactId) {
        if (contactId == null) aiPersonaProfileRepository.deleteByPersonaIdAndContactIdIsNull(personaId);
        else aiPersonaProfileRepository.deleteByPersonaIdAndContactId(personaId, contactId);
    }

    private AIPersona requirePersona(Long personaId) {
        return aiPersonaRepository.findById(personaId).orElseThrow(() -> new EntityNotFoundException("Persona not found"));
    }

    private void ensureDefaultPersonas() {
        if (aiPersonaRepository.count() > 0) {
            return;
        }
        AIPersona friendly = new AIPersona();
        friendly.setName("暖心陪聊");
        friendly.setIcon("😊");
        friendly.setDescription("语气温和、自然、有边界感，优先安抚和推进沟通。");
        friendly.setToneExamples(List.of("我先帮你看看", "收到，这个我来跟进"));
        friendly.setDoList(List.of("简洁清楚", "保持礼貌", "适度共情"));
        friendly.setDontList(List.of("命令式语气", "过度承诺"));
        friendly.setPreset(true);
        friendly.setActive(true);
        friendly.setCreatedAt(LocalDateTime.now());
        friendly.setUpdatedAt(LocalDateTime.now());

        AIPersona concise = new AIPersona();
        concise.setName("高效简洁");
        concise.setIcon("⚡");
        concise.setDescription("短句回复，明确下一步动作，减少冗余表达。");
        concise.setToneExamples(List.of("已收到，处理中", "明白，稍后给你结果"));
        concise.setDoList(List.of("一句话总结", "动作导向"));
        concise.setDontList(List.of("长段解释", "模糊措辞"));
        concise.setPreset(true);
        concise.setActive(false);
        concise.setCreatedAt(LocalDateTime.now());
        concise.setUpdatedAt(LocalDateTime.now());

        aiPersonaRepository.save(friendly);
        aiPersonaRepository.save(concise);
    }

    private AIPersonaProfile getProfileEntity(Long personaId, Long contactId) {
        return contactId == null
                ? aiPersonaProfileRepository.findFirstByPersonaIdAndContactIdIsNullOrderByUpdatedAtDescIdDesc(personaId).orElse(null)
                : aiPersonaProfileRepository.findFirstByPersonaIdAndContactIdOrderByUpdatedAtDescIdDesc(personaId, contactId).orElse(null);
    }

    private LocalDateTime scopeStart(String scope) {
        return switch (scope == null ? "recent_90d" : scope) {
            case "recent_30d" -> LocalDateTime.now().minusDays(30);
            case "all" -> LocalDateTime.of(1970, 1, 1, 0, 0);
            default -> LocalDateTime.now().minusDays(90);
        };
    }

    private Map<String, Object> buildSummaryV2(AIPersona persona, Long contactId, List<Message> rows, List<Message> selfRows, Long lastMessageId) {
        Map<String, Object> summary = ProfileSummaryHelper.emptySummaryV2(persona.getName(), contactId);
        List<String> texts = selfRows.stream().map(Message::getContent).toList();
        Map<String, Object> layers = ProfileSummaryHelper.asMap(summary.get("persona_layers"));
        Map<String, Object> style = ProfileSummaryHelper.asMap(layers.get("layer2_style"));
        style.put("avg_length", texts.stream().mapToInt(t -> t == null ? 0 : t.length()).average().orElse(0));
        style.put("opening_phrases", texts.stream().filter(t -> t != null && t.length() >= 4).map(t -> t.substring(0, 4)).distinct().limit(8).toList());
        style.put("emoji_preference", extractTokens(texts, "[\\uD83C-\\uDBFF\\uDC00-\\uDFFF]", 8));
        layers.put("layer2_style", style);
        Map<String, Object> memory = ProfileSummaryHelper.asMap(summary.get("memory_profile"));
        memory.put("ongoing_topics", extractTokens(rows.stream().map(Message::getContent).toList(), "[\\u4e00-\\u9fff]{2,8}|[A-Za-z]{3,}", 8));
        summary.put("memory_profile", memory);
        summary.put("persona_layers", layers);
        summary.put("evidence", Map.of("source_message_count", selfRows.size(), "sample_pairs", Math.max(0, selfRows.size() - 1), "last_message_id", lastMessageId == null ? 0 : lastMessageId));
        return summary;
    }

    private Map<String, Object> mergeSummary(Map<String, Object> oldSummary, Map<String, Object> incoming) {
        Map<String, Object> merged = ProfileSummaryHelper.normalizeSummaryV2(oldSummary);
        Map<String, Object> oldLayers = ProfileSummaryHelper.asMap(merged.get("persona_layers"));
        Map<String, Object> newLayers = ProfileSummaryHelper.asMap(incoming.get("persona_layers"));
        Map<String, Object> oldStyle = ProfileSummaryHelper.asMap(oldLayers.get("layer2_style"));
        Map<String, Object> newStyle = ProfileSummaryHelper.asMap(newLayers.get("layer2_style"));
        List<String> conflicts = new ArrayList<>();
        Object oldTone = oldStyle.get("tone");
        Object newTone = newStyle.get("tone");
        if (oldTone != null && newTone != null && !String.valueOf(oldTone).equals(String.valueOf(newTone))) {
            conflicts.add("tone: " + oldTone + " -> " + newTone);
        }
        oldStyle.putAll(newStyle);
        oldLayers.put("layer2_style", oldStyle);
        merged.put("persona_layers", oldLayers);
        Map<String, Object> memory = ProfileSummaryHelper.asMap(merged.get("memory_profile"));
        Map<String, Object> incomingMemory = ProfileSummaryHelper.asMap(incoming.get("memory_profile"));
        memory.put("ongoing_topics", ProfileSummaryHelper.mergeUniqueStrings(
                ProfileSummaryHelper.asStringList(memory.get("ongoing_topics")),
                ProfileSummaryHelper.asStringList(incomingMemory.get("ongoing_topics")), 10));
        merged.put("memory_profile", memory);
        merged.put("conflict_candidates", ProfileSummaryHelper.mergeUniqueStrings(
                ProfileSummaryHelper.asStringList(merged.get("conflict_candidates")), conflicts, 20));
        merged.put("evidence", incoming.get("evidence"));
        return merged;
    }

    private List<String> extractTokens(List<String> texts, String regex, int limit) {
        Map<String, Integer> count = new HashMap<>();
        Pattern pattern = Pattern.compile(regex);
        for (String text : texts) {
            if (text == null) continue;
            Matcher matcher = pattern.matcher(text);
            while (matcher.find()) {
                String token = matcher.group().trim().toLowerCase();
                if (token.isBlank()) continue;
                count.put(token, count.getOrDefault(token, 0) + 1);
            }
        }
        return count.entrySet().stream().sorted((a, b) -> Integer.compare(b.getValue(), a.getValue())).map(Map.Entry::getKey).limit(limit).toList();
    }

    private Map<String, Object> wrapObject(Object value) {
        if (value instanceof Map<?, ?> map) {
            Map<String, Object> out = new HashMap<>();
            for (Map.Entry<?, ?> entry : map.entrySet()) out.put(String.valueOf(entry.getKey()), entry.getValue());
            return out;
        }
        return Map.of("value", value);
    }

    private AIPersonaResponse toResponse(AIPersona persona) {
        return new AIPersonaResponse(persona.getId(), persona.getName(), persona.getIcon(), persona.getDescription(),
                persona.getToneExamples(), persona.getDoList(), persona.getDontList(), persona.getPreset(), persona.getActive(), persona.getCreatedAt());
    }
}
