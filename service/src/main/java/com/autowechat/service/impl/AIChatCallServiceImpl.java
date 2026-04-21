package com.autowechat.service.impl;

import com.autowechat.domain.entity.AICallLog;
import com.autowechat.domain.repository.AICallLogRepository;
import com.autowechat.service.AIChatCallService;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Service;

@Service
public class AIChatCallServiceImpl implements AIChatCallService {

    private static final String DEFAULT_SCENE = "unknown";
    private static final String DEFAULT_PROVIDER = "spring-ai";
    private static final String SPRING_AI_URL = "spring-ai://chat";
    private static final String CHAT_COMPLETIONS_PATH = "/chat/completions";
    private static final String DEFAULT_MODEL = "gpt-4.1-mini";
    private static final Logger log = LoggerFactory.getLogger(AIChatCallServiceImpl.class);

    private final ObjectProvider<ChatModel> chatModelProvider;
    private final AICallLogRepository aiCallLogRepository;
    private final ObjectMapper objectMapper = new ObjectMapper();

    public AIChatCallServiceImpl(
            ObjectProvider<ChatModel> chatModelProvider,
            AICallLogRepository aiCallLogRepository
    ) {
        this.chatModelProvider = chatModelProvider;
        this.aiCallLogRepository = aiCallLogRepository;
    }

    @Override
    public AIChatCallResult call(AIChatCallRequest request) {
        String traceId = nextTraceId();
        LocalDateTime startedAt = LocalDateTime.now();

        ChatModel chatModel = chatModelProvider.getIfAvailable();
        if (chatModel != null) {
            AIChatCallResult springResult = callBySpringAi(request, traceId, startedAt);
            if (springResult.success()) {
                return springResult;
            }
            if (canUseHttpFallback(request)) {
                log.warn(
                        "Spring AI call failed, fallback to HTTP compatible API: traceId={}, scene={}, configId={}, model={}",
                        traceId,
                        request.scene(),
                        request.configId(),
                        request.model()
                );
                return callByHttpCompatible(request, traceId, startedAt, 2);
            }
            return springResult;
        }

        if (canUseHttpFallback(request)) {
            log.warn(
                    "No ChatModel configured, using HTTP compatible API: traceId={}, scene={}, configId={}, model={}",
                    traceId,
                    request.scene(),
                    request.configId(),
                    request.model()
            );
            return callByHttpCompatible(request, traceId, startedAt, 1);
        }

        String noModelReason = "No ChatModel configured";
        log.error(
                "AI call failed: traceId={}, scene={}, reason={}, and HTTP fallback unavailable(baseUrl/apiKey missing)",
                traceId,
                request.scene(),
                noModelReason
        );
        persistLog(
                request,
                traceId,
                startedAt,
                0,
                "spring-ai",
                1,
                "CHAT",
                SPRING_AI_URL,
                Map.of("content-type", "application/json"),
                Map.of(),
                null,
                null,
                noModelReason,
                false
        );
        return new AIChatCallResult(false, traceId, null, noModelReason);
    }

    private AIChatCallResult callBySpringAi(AIChatCallRequest request, String traceId, LocalDateTime startedAt) {
        long startedMs = System.currentTimeMillis();
        ChatModel chatModel = chatModelProvider.getIfAvailable();
        if (chatModel == null) {
            return new AIChatCallResult(false, traceId, null, "No ChatModel configured");
        }
        try {
            OpenAiChatOptions.Builder optionsBuilder = OpenAiChatOptions.builder();
            if (request.model() != null && !request.model().isBlank()) {
                optionsBuilder.model(request.model().trim());
            }
            if (request.temperature() != null) {
                optionsBuilder.temperature(request.temperature());
            }
            if (request.maxTokens() != null) {
                optionsBuilder.maxTokens(request.maxTokens());
            }

            String content = ChatClient.builder(chatModel)
                    .build()
                    .prompt()
                    .system(defaultString(request.systemPrompt()))
                    .user(defaultString(request.userPrompt()))
                    .options(optionsBuilder.build())
                    .call()
                    .content();

            int duration = (int) (System.currentTimeMillis() - startedMs);
            persistLog(
                    request,
                    traceId,
                    startedAt,
                    duration,
                    "spring-ai",
                    1,
                    "CHAT",
                    SPRING_AI_URL,
                    Map.of("content-type", "application/json"),
                    Map.of(),
                    200,
                    content,
                    null,
                    true
            );
            log.info(
                    "AI call succeeded: traceId={}, scene={}, configId={}, model={}, durationMs={}, channel=spring-ai",
                    traceId,
                    request.scene(),
                    request.configId(),
                    request.model(),
                    duration
            );
            return new AIChatCallResult(true, traceId, content, null);
        } catch (Exception ex) {
            int duration = (int) (System.currentTimeMillis() - startedMs);
            String error = ex.getMessage() == null ? ex.getClass().getSimpleName() : ex.getMessage();
            log.error(
                    "AI spring call exception: traceId={}, scene={}, configId={}, model={}, error={}",
                    traceId,
                    request.scene(),
                    request.configId(),
                    request.model(),
                    error,
                    ex
            );
            persistLog(
                    request,
                    traceId,
                    startedAt,
                    duration,
                    "spring-ai",
                    1,
                    "CHAT",
                    SPRING_AI_URL,
                    Map.of("content-type", "application/json"),
                    Map.of(),
                    null,
                    null,
                    error,
                    false
            );
            return new AIChatCallResult(false, traceId, null, error);
        }
    }

    private AIChatCallResult callByHttpCompatible(
            AIChatCallRequest request,
            String traceId,
            LocalDateTime startedAt,
            int attemptIndex
    ) {
        long startedMs = System.currentTimeMillis();
        String endpoint = normalizeUrl(request.baseUrl());
        String method = "POST";

        Map<String, Object> payload = buildHttpPayload(request);
        Map<String, Object> requestHeaders = buildRequestHeaders(request.apiKey());
        try {
            int timeoutSeconds = request.timeoutSeconds() == null || request.timeoutSeconds() <= 0 ? 30 : request.timeoutSeconds();
            String requestBodyText = objectMapper.writeValueAsString(payload);
            HttpRequest httpRequest = HttpRequest.newBuilder(URI.create(endpoint))
                    .timeout(Duration.ofSeconds(timeoutSeconds))
                    .header("Content-Type", "application/json")
                    .header("Authorization", "Bearer " + request.apiKey().trim())
                    .POST(HttpRequest.BodyPublishers.ofString(requestBodyText))
                    .build();

            HttpResponse<String> response = HttpClient.newHttpClient().send(httpRequest, HttpResponse.BodyHandlers.ofString());
            int duration = (int) (System.currentTimeMillis() - startedMs);
            int status = response.statusCode();
            String responseBody = response.body();
            Map<String, Object> responseHeaders = toResponseHeaders(response);

            if (status >= 200 && status < 300) {
                String content = extractContent(responseBody);
                if (content == null || content.isBlank()) {
                    content = responseBody;
                }
                persistLog(
                        request,
                        traceId,
                        startedAt,
                        duration,
                        "http-fallback",
                        attemptIndex,
                        method,
                        endpoint,
                        requestHeaders,
                        responseHeaders,
                        status,
                        responseBody,
                        null,
                        true
                );
                log.info(
                        "AI call succeeded: traceId={}, scene={}, configId={}, model={}, durationMs={}, channel=http-fallback,status={}",
                        traceId,
                        request.scene(),
                        request.configId(),
                        request.model(),
                        duration,
                        status
                );
                return new AIChatCallResult(true, traceId, content, null);
            }

            String error = "HTTP " + status + ": " + truncate(responseBody, 1000);
            log.error(
                    "AI http call failed: traceId={}, scene={}, configId={}, model={}, status={}, error={}",
                    traceId,
                    request.scene(),
                    request.configId(),
                    request.model(),
                    status,
                    error
            );
            persistLog(
                    request,
                    traceId,
                    startedAt,
                    duration,
                    "http-fallback",
                    attemptIndex,
                    method,
                    endpoint,
                    requestHeaders,
                    responseHeaders,
                    status,
                    responseBody,
                    error,
                    false
            );
            return new AIChatCallResult(false, traceId, null, error);
        } catch (Exception ex) {
            int duration = (int) (System.currentTimeMillis() - startedMs);
            String error = ex.getMessage() == null ? ex.getClass().getSimpleName() : ex.getMessage();
            log.error(
                    "AI http call exception: traceId={}, scene={}, configId={}, model={}, error={}",
                    traceId,
                    request.scene(),
                    request.configId(),
                    request.model(),
                    error,
                    ex
            );
            persistLog(
                    request,
                    traceId,
                    startedAt,
                    duration,
                    "http-fallback",
                    attemptIndex,
                    method,
                    endpoint,
                    requestHeaders,
                    Map.of(),
                    null,
                    null,
                    error,
                    false
            );
            return new AIChatCallResult(false, traceId, null, error);
        }
    }

    private void persistLog(
            AIChatCallRequest request,
            String traceId,
            LocalDateTime startedAt,
            int durationMs,
            String attemptLabel,
            int attemptIndex,
            String method,
            String url,
            Map<String, Object> requestHeaders,
            Map<String, Object> responseHeaders,
            Integer statusCode,
            String responseBody,
            String errorMessage,
            boolean success
    ) {
        AICallLog row = new AICallLog();
        row.setTraceId(traceId);
        row.setScene(defaultString(request.scene()).isBlank() ? DEFAULT_SCENE : request.scene());
        row.setConfigId(request.configId());
        row.setProvider(defaultString(request.provider()).isBlank() ? DEFAULT_PROVIDER : request.provider());
        row.setModel(defaultString(request.model()));
        row.setUrl(url);
        row.setMethod(method);
        row.setAttemptLabel(attemptLabel);
        row.setAttemptIndex(attemptIndex);
        row.setRequestHeadersJson(safeBody(requestHeaders));
        row.setRequestBodyJson(safeBody(request.requestBody()));
        row.setResponseStatusCode(statusCode);
        row.setResponseHeadersJson(safeBody(responseHeaders));
        row.setResponseBodyText(responseBody);
        row.setSuccess(success);
        row.setErrorMessage(errorMessage);
        row.setDurationMs(durationMs);
        row.setCreatedAt(startedAt);
        aiCallLogRepository.save(row);
    }

    private Map<String, Object> safeBody(Map<String, Object> body) {
        if (body == null) {
            return new LinkedHashMap<>();
        }
        return new LinkedHashMap<>(body);
    }

    private String normalizeUrl(String baseUrl) {
        if (baseUrl == null || baseUrl.isBlank()) {
            return "";
        }
        String value = baseUrl.trim();
        if (value.endsWith("/")) {
            value = value.substring(0, value.length() - 1);
        }
        if (!value.endsWith("/v1")) {
            value = value + "/v1";
        }
        return value + CHAT_COMPLETIONS_PATH;
    }

    private boolean canUseHttpFallback(AIChatCallRequest request) {
        return request != null
                && request.baseUrl() != null
                && !request.baseUrl().isBlank()
                && request.apiKey() != null
                && !request.apiKey().isBlank();
    }

    private Map<String, Object> buildHttpPayload(AIChatCallRequest request) {
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("model", defaultModel(request.model()));

        List<Map<String, String>> messages = new ArrayList<>();
        if (request.systemPrompt() != null && !request.systemPrompt().isBlank()) {
            messages.add(Map.of("role", "system", "content", request.systemPrompt()));
        }
        messages.add(Map.of("role", "user", "content", defaultString(request.userPrompt())));
        payload.put("messages", messages);
        payload.put("stream", false);

        if (request.temperature() != null) {
            payload.put("temperature", request.temperature());
        }
        if (request.maxTokens() != null) {
            payload.put("max_tokens", request.maxTokens());
        }
        return payload;
    }

    private Map<String, Object> buildRequestHeaders(String apiKey) {
        Map<String, Object> headers = new LinkedHashMap<>();
        headers.put("content-type", "application/json");
        if (apiKey != null && !apiKey.isBlank()) {
            headers.put("authorization", "Bearer " + maskApiKey(apiKey));
        }
        return headers;
    }

    private Map<String, Object> toResponseHeaders(HttpResponse<String> response) {
        Map<String, Object> headers = new LinkedHashMap<>();
        response.headers().map().forEach((k, v) -> headers.put(k, String.join(",", v)));
        return headers;
    }

    private String extractContent(String responseBody) {
        if (responseBody == null || responseBody.isBlank()) {
            return "";
        }
        try {
            JsonNode root = objectMapper.readTree(responseBody);
            JsonNode choices = root.path("choices");
            if (choices.isArray() && !choices.isEmpty()) {
                String content = choices.get(0).path("message").path("content").asText("");
                if (!content.isBlank()) {
                    return content;
                }
            }
            String outputText = root.path("output_text").asText("");
            if (!outputText.isBlank()) {
                return outputText;
            }
        } catch (Exception ignore) {
            // Keep raw body fallback.
        }
        return responseBody;
    }

    private String maskApiKey(String apiKey) {
        String value = apiKey == null ? "" : apiKey.trim();
        if (value.length() <= 8) {
            return "********";
        }
        return value.substring(0, 4) + "****" + value.substring(value.length() - 4);
    }

    private String truncate(String value, int maxLen) {
        if (value == null) {
            return "";
        }
        if (value.length() <= maxLen) {
            return value;
        }
        return value.substring(0, maxLen);
    }

    private String defaultModel(String model) {
        if (model == null || model.isBlank()) {
            return DEFAULT_MODEL;
        }
        return model.trim();
    }

    private String nextTraceId() {
        return UUID.randomUUID().toString().replace("-", "");
    }

    private String defaultString(String value) {
        return value == null ? "" : value;
    }
}
