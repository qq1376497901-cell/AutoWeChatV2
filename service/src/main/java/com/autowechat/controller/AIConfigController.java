package com.autowechat.controller;

import com.autowechat.domain.entity.AICallLog;
import com.autowechat.domain.repository.AICallLogRepository;
import com.autowechat.dto.ai.AIConfigCreateRequest;
import com.autowechat.dto.ai.AIConfigListResponse;
import com.autowechat.dto.ai.AIConfigResponse;
import com.autowechat.dto.ai.AIConfigUpdateRequest;
import com.autowechat.dto.ai.AIModelsRequest;
import com.autowechat.dto.ai.AIModelsResponse;
import com.autowechat.dto.ai.AIPersonaCorrectionRequest;
import com.autowechat.dto.ai.AIPersonaCorrectionResponse;
import com.autowechat.dto.ai.AIPersonaCreateRequest;
import com.autowechat.dto.ai.AIPersonaListResponse;
import com.autowechat.dto.ai.AIPersonaProfileResponse;
import com.autowechat.dto.ai.AIPersonaResponse;
import com.autowechat.dto.ai.AIPersonaTrainRequest;
import com.autowechat.dto.ai.AIPersonaTrainResponse;
import com.autowechat.dto.ai.AIPersonaUpdateRequest;
import com.autowechat.dto.ai.AITestRequest;
import com.autowechat.dto.ai.AITestResult;
import com.autowechat.dto.common.SimpleSuccessResult;
import com.autowechat.service.AIConfigService;
import com.autowechat.service.AIPersonaService;
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.Valid;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/v1/ai")
public class AIConfigController {

    private final AIConfigService aiConfigService;
    private final AIPersonaService aiPersonaService;
    private final AICallLogRepository aiCallLogRepository;

    public AIConfigController(AIConfigService aiConfigService, AIPersonaService aiPersonaService, AICallLogRepository aiCallLogRepository) {
        this.aiConfigService = aiConfigService;
        this.aiPersonaService = aiPersonaService;
        this.aiCallLogRepository = aiCallLogRepository;
    }

    /**
     * 获取 AI 配置列表。
     */
    @GetMapping("/configs")
    public AIConfigListResponse getConfigs() {
        return aiConfigService.list();
    }

    /**
     * 获取单个 AI 配置详情。
     */
    @GetMapping("/configs/{configId}")
    public AIConfigResponse getConfig(@PathVariable Long configId) {
        return aiConfigService.get(configId);
    }

    /**
     * 新建 AI 配置。
     */
    @PostMapping("/configs")
    public AIConfigResponse createConfig(@Valid @RequestBody AIConfigCreateRequest request) {
        return aiConfigService.create(request);
    }

    /**
     * 更新指定 AI 配置。
     */
    @PutMapping("/configs/{configId}")
    public AIConfigResponse updateConfig(@PathVariable Long configId, @RequestBody AIConfigUpdateRequest request) {
        return aiConfigService.update(configId, request);
    }

    /**
     * 删除指定 AI 配置。
     */
    @DeleteMapping("/configs/{configId}")
    public SimpleSuccessResult deleteConfig(@PathVariable Long configId) {
        aiConfigService.delete(configId);
        return SimpleSuccessResult.ok();
    }

    /**
     * 激活指定 AI 配置，并设置为当前生效配置。
     */
    @PatchMapping("/configs/{configId}/activate")
    public SimpleSuccessResult activateConfig(@PathVariable Long configId) {
        aiConfigService.activate(configId);
        return SimpleSuccessResult.ok();
    }

    /**
     * 测试一组临时 AI 配置参数连通性与可用性。
     */
    @PostMapping("/configs/test")
    public AITestResult testConfig(@Valid @RequestBody AITestRequest request) {
        return aiConfigService.test(request);
    }

    /**
     * 测试已保存的 AI 配置。
     */
    @PostMapping("/configs/{configId}/test")
    public AITestResult testSavedConfig(@PathVariable Long configId) {
        return aiConfigService.testSaved(configId);
    }

    /**
     * 根据提供商配置拉取模型列表。
     */
    @PostMapping("/configs/models")
    public AIModelsResponse fetchModels(@Valid @RequestBody AIModelsRequest request) {
        return aiConfigService.models(request);
    }

    /**
     * 获取人格（Persona）列表。
     */
    @GetMapping("/personas")
    public AIPersonaListResponse getPersonas() {
        return aiPersonaService.list();
    }

    /**
     * 创建人格（Persona）。
     */
    @PostMapping("/personas")
    public AIPersonaResponse createPersona(@Valid @RequestBody AIPersonaCreateRequest request) {
        return aiPersonaService.create(request);
    }

    /**
     * 更新指定人格（Persona）。
     */
    @PutMapping("/personas/{personaId}")
    public AIPersonaResponse updatePersona(@PathVariable Long personaId, @RequestBody AIPersonaUpdateRequest request) {
        return aiPersonaService.update(personaId, request);
    }

    /**
     * 删除指定人格（Persona）。
     */
    @DeleteMapping("/personas/{personaId}")
    public SimpleSuccessResult deletePersona(@PathVariable Long personaId) {
        aiPersonaService.delete(personaId);
        return SimpleSuccessResult.ok();
    }

    /**
     * 激活指定人格（Persona）。
     */
    @PatchMapping("/personas/{personaId}/activate")
    public SimpleSuccessResult activatePersona(@PathVariable Long personaId) {
        aiPersonaService.activate(personaId);
        return SimpleSuccessResult.ok();
    }

    /**
     * 触发指定人格训练。
     */
    @PostMapping("/personas/{personaId}/train")
    public AIPersonaTrainResponse trainPersona(@PathVariable Long personaId, @RequestBody AIPersonaTrainRequest request) {
        return aiPersonaService.train(personaId, request);
    }

    /**
     * 为指定人格新增纠偏样本。
     */
    @PostMapping("/personas/{personaId}/corrections")
    public AIPersonaCorrectionResponse addPersonaCorrection(@PathVariable Long personaId, @RequestBody AIPersonaCorrectionRequest request) {
        return aiPersonaService.addCorrection(personaId, request);
    }

    /**
     * 获取指定人格画像，可按联系人维度读取。
     */
    @GetMapping("/personas/{personaId}/profile")
    public AIPersonaProfileResponse getPersonaProfile(
            @PathVariable Long personaId,
            @RequestParam(name = "contact_id", required = false) Long contactId
    ) {
        return aiPersonaService.getProfile(personaId, contactId);
    }

    /**
     * 删除指定人格画像，可按联系人维度删除。
     */
    @DeleteMapping("/personas/{personaId}/profile")
    public SimpleSuccessResult deletePersonaProfile(
            @PathVariable Long personaId,
            @RequestParam(name = "contact_id", required = false) Long contactId
    ) {
        aiPersonaService.deleteProfile(personaId, contactId);
        return SimpleSuccessResult.ok();
    }

    /**
     * 分页查询 AI 调用日志，并支持多条件筛选。
     */
    @GetMapping("/call-logs")
    public AICallLogListResponse getCallLogs(
            @RequestParam(defaultValue = "1") int page,
            @RequestParam(name = "page_size", defaultValue = "20") int pageSize,
            @RequestParam(required = false) String scene,
            @RequestParam(required = false) Boolean success,
            @RequestParam(required = false) String provider,
            @RequestParam(name = "config_id", required = false) Long configId,
            @RequestParam(required = false) String traceId,
            @RequestParam(required = false) String keyword,
            @RequestParam(name = "time_from", required = false) String timeFrom,
            @RequestParam(name = "time_to", required = false) String timeTo
    ) {
        int safePage = Math.max(1, page);
        int safePageSize = Math.min(100, Math.max(1, pageSize));
        LocalDateTime from = parseDateTime(timeFrom, "time_from");
        LocalDateTime to = parseDateTime(timeTo, "time_to");

        List<AICallLog> filtered = aiCallLogRepository.findAll().stream()
                .filter(log -> scene == null || scene.isBlank() || equalsIgnoreCase(log.getScene(), scene))
                .filter(log -> success == null || success.equals(log.getSuccess()))
                .filter(log -> provider == null || provider.isBlank() || equalsIgnoreCase(log.getProvider(), provider))
                .filter(log -> configId == null || configId.equals(log.getConfigId()))
                .filter(log -> traceId == null || traceId.isBlank() || containsIgnoreCase(log.getTraceId(), traceId))
                .filter(log -> matchesKeyword(log, keyword))
                .filter(log -> from == null || (log.getCreatedAt() != null && !log.getCreatedAt().isBefore(from)))
                .filter(log -> to == null || (log.getCreatedAt() != null && !log.getCreatedAt().isAfter(to)))
                .sorted(
                        Comparator.comparing(AICallLog::getCreatedAt, Comparator.nullsLast(LocalDateTime::compareTo))
                                .thenComparing(AICallLog::getId, Comparator.nullsLast(Long::compareTo))
                                .reversed()
                )
                .toList();

        int total = filtered.size();
        int fromIndex = Math.min((safePage - 1) * safePageSize, total);
        int toIndex = Math.min(fromIndex + safePageSize, total);
        List<AICallLogItemResponse> items = filtered.subList(fromIndex, toIndex).stream().map(this::toItem).toList();
        return new AICallLogListResponse(items, total);
    }

    /**
     * 获取单条 AI 调用日志详情。
     */
    @GetMapping("/call-logs/{logId}")
    public AICallLogDetailResponse getCallLogDetail(@PathVariable Long logId) {
        AICallLog log = aiCallLogRepository.findById(logId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Call log not found"));
        return toDetail(log);
    }

    /**
     * 清理 AI 调用日志，支持全量删除或按时间删除。
     */
    @DeleteMapping("/call-logs")
    public AICallLogDeleteResponse clearCallLogs(
            @RequestParam(required = false) String before,
            @RequestParam(required = false) Boolean all
    ) {
        int deletedCount;
        if (Boolean.TRUE.equals(all)) {
            deletedCount = aiCallLogRepository.deleteAllLogs();
        } else if (before != null && !before.isBlank()) {
            LocalDateTime beforeTime = parseDateTime(before, "before");
            if (beforeTime == null) {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "before is invalid");
            }
            deletedCount = aiCallLogRepository.deleteByCreatedAtBeforeOrEqual(beforeTime);
        } else {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Specify all=true or before");
        }
        return new AICallLogDeleteResponse(true, deletedCount);
    }

    private AICallLogItemResponse toItem(AICallLog log) {
        return new AICallLogItemResponse(
                log.getId(),
                log.getTraceId(),
                log.getScene(),
                log.getConfigId(),
                log.getProvider(),
                log.getModel(),
                log.getUrl(),
                log.getMethod(),
                log.getAttemptLabel(),
                log.getAttemptIndex(),
                log.getResponseStatusCode(),
                Boolean.TRUE.equals(log.getSuccess()),
                log.getErrorMessage(),
                log.getDurationMs(),
                log.getCreatedAt()
        );
    }

    private AICallLogDetailResponse toDetail(AICallLog log) {
        return new AICallLogDetailResponse(
                log.getId(),
                log.getTraceId(),
                log.getScene(),
                log.getConfigId(),
                log.getProvider(),
                log.getModel(),
                log.getUrl(),
                log.getMethod(),
                log.getAttemptLabel(),
                log.getAttemptIndex(),
                log.getResponseStatusCode(),
                Boolean.TRUE.equals(log.getSuccess()),
                log.getErrorMessage(),
                log.getDurationMs(),
                log.getCreatedAt(),
                log.getRequestHeadersJson(),
                log.getRequestBodyJson(),
                log.getResponseHeadersJson(),
                log.getResponseBodyText()
        );
    }

    private boolean matchesKeyword(AICallLog log, String keyword) {
        if (keyword == null || keyword.isBlank()) {
            return true;
        }
        String k = keyword.trim().toLowerCase(Locale.ROOT);
        return containsIgnoreCase(log.getUrl(), k)
                || containsIgnoreCase(log.getModel(), k)
                || containsIgnoreCase(log.getErrorMessage(), k)
                || containsIgnoreCase(log.getTraceId(), k);
    }

    private boolean containsIgnoreCase(String text, String keyword) {
        if (text == null || keyword == null) {
            return false;
        }
        return text.toLowerCase(Locale.ROOT).contains(keyword.toLowerCase(Locale.ROOT));
    }

    private boolean equalsIgnoreCase(String left, String right) {
        if (left == null || right == null) {
            return false;
        }
        return left.equalsIgnoreCase(right);
    }

    private LocalDateTime parseDateTime(String raw, String fieldName) {
        if (raw == null || raw.isBlank()) {
            return null;
        }
        try {
            if (raw.endsWith("Z") || raw.contains("+")) {
                return OffsetDateTime.parse(raw).toLocalDateTime();
            }
            return LocalDateTime.parse(raw);
        } catch (DateTimeParseException ex) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, fieldName + " format invalid");
        }
    }

    public record AICallLogListResponse(
            List<AICallLogItemResponse> items,
            int total
    ) {
    }

    public record AICallLogItemResponse(
            Long id,
            @JsonProperty("trace_id") String traceId,
            String scene,
            @JsonProperty("config_id") Long configId,
            String provider,
            String model,
            String url,
            String method,
            @JsonProperty("attempt_label") String attemptLabel,
            @JsonProperty("attempt_index") Integer attemptIndex,
            @JsonProperty("response_status_code") Integer responseStatusCode,
            boolean success,
            @JsonProperty("error_message") String errorMessage,
            @JsonProperty("duration_ms") Integer durationMs,
            @JsonProperty("created_at") LocalDateTime createdAt
    ) {
    }

    public record AICallLogDetailResponse(
            Long id,
            @JsonProperty("trace_id") String traceId,
            String scene,
            @JsonProperty("config_id") Long configId,
            String provider,
            String model,
            String url,
            String method,
            @JsonProperty("attempt_label") String attemptLabel,
            @JsonProperty("attempt_index") Integer attemptIndex,
            @JsonProperty("response_status_code") Integer responseStatusCode,
            boolean success,
            @JsonProperty("error_message") String errorMessage,
            @JsonProperty("duration_ms") Integer durationMs,
            @JsonProperty("created_at") LocalDateTime createdAt,
            @JsonProperty("request_headers_json") java.util.Map<String, Object> requestHeadersJson,
            @JsonProperty("request_body_json") java.util.Map<String, Object> requestBodyJson,
            @JsonProperty("response_headers_json") java.util.Map<String, Object> responseHeadersJson,
            @JsonProperty("response_body_text") String responseBodyText
    ) {
    }

    public record AICallLogDeleteResponse(
            boolean success,
            @JsonProperty("deleted_count") int deletedCount
    ) {
    }
}
