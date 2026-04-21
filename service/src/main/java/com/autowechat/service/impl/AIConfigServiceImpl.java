package com.autowechat.service.impl;

import com.autowechat.domain.entity.AIConfig;
import com.autowechat.domain.enums.AIProvider;
import com.autowechat.domain.repository.AIConfigRepository;
import com.autowechat.dto.ai.AIConfigCreateRequest;
import com.autowechat.dto.ai.AIConfigListResponse;
import com.autowechat.dto.ai.AIConfigResponse;
import com.autowechat.dto.ai.AIConfigUpdateRequest;
import com.autowechat.dto.ai.AIModelsRequest;
import com.autowechat.dto.ai.AIModelsResponse;
import com.autowechat.dto.ai.AITestRequest;
import com.autowechat.dto.ai.AITestResult;
import com.autowechat.service.AIConfigService;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.persistence.EntityNotFoundException;
import jakarta.transaction.Transactional;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.springframework.stereotype.Service;

@Service
public class AIConfigServiceImpl implements AIConfigService {

    private final AIConfigRepository aiConfigRepository;
    private final ObjectMapper objectMapper = new ObjectMapper();

    public AIConfigServiceImpl(AIConfigRepository aiConfigRepository) {
        this.aiConfigRepository = aiConfigRepository;
    }

    @Override
    public AIConfigListResponse list() {
        List<AIConfigResponse> items = aiConfigRepository.findAllByOrderByIsActiveDescCreatedAtDesc().stream()
                .map(this::toResponse)
                .toList();
        return new AIConfigListResponse(items, items.size());
    }

    @Override
    public AIConfigResponse get(Long configId) {
        AIConfig config = aiConfigRepository.findById(configId)
                .orElseThrow(() -> new EntityNotFoundException("AI config not found"));
        return toResponse(config);
    }

    @Override
    @Transactional
    public AIConfigResponse create(AIConfigCreateRequest request) {
        aiConfigRepository.deactivateAll();

        AIConfig config = new AIConfig();
        config.setName(request.name());
        config.setProvider(parseProvider(request.provider()));
        config.setBaseUrl(request.baseUrl().trim());
        config.setApiKey(request.apiKey().trim());
        config.setModel(request.model().trim());
        config.setTemperature(request.temperature());
        config.setMaxTokens(request.maxTokens());
        config.setTimeout(request.timeout());
        config.setActive(true);
        config.setCreatedAt(LocalDateTime.now());
        config.setUpdatedAt(LocalDateTime.now());
        return toResponse(aiConfigRepository.save(config));
    }

    @Override
    @Transactional
    public AIConfigResponse update(Long configId, AIConfigUpdateRequest request) {
        AIConfig config = aiConfigRepository.findById(configId)
                .orElseThrow(() -> new EntityNotFoundException("AI config not found"));
        if (request.name() != null) {
            config.setName(request.name());
        }
        if (request.provider() != null) {
            config.setProvider(parseProvider(request.provider()));
        }
        if (request.baseUrl() != null) {
            config.setBaseUrl(request.baseUrl().trim());
        }
        if (request.apiKey() != null) {
            config.setApiKey(request.apiKey().trim());
        }
        if (request.model() != null) {
            config.setModel(request.model().trim());
        }
        if (request.temperature() != null) {
            config.setTemperature(request.temperature());
        }
        if (request.maxTokens() != null) {
            config.setMaxTokens(request.maxTokens());
        }
        if (request.timeout() != null) {
            config.setTimeout(request.timeout());
        }
        config.setUpdatedAt(LocalDateTime.now());
        return toResponse(aiConfigRepository.save(config));
    }

    @Override
    @Transactional
    public void delete(Long configId) {
        AIConfig config = aiConfigRepository.findById(configId)
                .orElseThrow(() -> new EntityNotFoundException("AI config not found"));
        if (Boolean.TRUE.equals(config.getActive())) {
            throw new IllegalArgumentException("Cannot delete active AI config");
        }
        aiConfigRepository.delete(config);
    }

    @Override
    @Transactional
    public void activate(Long configId) {
        AIConfig config = aiConfigRepository.findById(configId)
                .orElseThrow(() -> new EntityNotFoundException("AI config not found"));
        aiConfigRepository.deactivateAll();
        config.setActive(true);
        config.setUpdatedAt(LocalDateTime.now());
        aiConfigRepository.save(config);
    }

    @Override
    public AITestResult test(AITestRequest request) {
        return performConnectionTest(request.baseUrl(), request.apiKey(), request.model());
    }

    @Override
    @Transactional
    public AITestResult testSaved(Long configId) {
        AIConfig config = aiConfigRepository.findById(configId)
                .orElseThrow(() -> new EntityNotFoundException("AI config not found"));
        AITestResult result = performConnectionTest(config.getBaseUrl(), config.getApiKey(), config.getModel());
        config.setLastTestAt(LocalDateTime.now());
        config.setLastTestResult(result.success() ? "success" : "failed");
        aiConfigRepository.save(config);
        return result;
    }

    @Override
    public AIModelsResponse models(AIModelsRequest request) {
        List<String> modelIds = fetchModels(request.baseUrl(), request.apiKey());
        return new AIModelsResponse(modelIds);
    }

    private AITestResult performConnectionTest(String baseUrl, String apiKey, String model) {
        long started = System.currentTimeMillis();
        try {
            String endpoint = normalizeBaseUrl(baseUrl) + "/chat/completions";
            Map<String, Object> payload = new HashMap<>();
            payload.put("model", model);
            payload.put("messages", List.of(Map.of("role", "user", "content", "Hello")));
            payload.put("stream", false);
            payload.put("max_tokens", 10);

            HttpRequest req = HttpRequest.newBuilder(URI.create(endpoint))
                    .timeout(Duration.ofSeconds(30))
                    .header("Content-Type", "application/json")
                    .header("Authorization", "Bearer " + apiKey)
                    .POST(HttpRequest.BodyPublishers.ofString(objectMapper.writeValueAsString(payload)))
                    .build();
            HttpResponse<String> response = HttpClient.newHttpClient().send(req, HttpResponse.BodyHandlers.ofString());
            int duration = (int) (System.currentTimeMillis() - started);
            if (response.statusCode() >= 200 && response.statusCode() < 300) {
                JsonNode json = objectMapper.readTree(response.body());
                String usedModel = json.path("model").asText(model);
                return new AITestResult(true, "连接成功", Map.of("name", usedModel), duration);
            }
            return new AITestResult(false, "连接失败: " + response.body(), null, duration);
        } catch (Exception e) {
            int duration = (int) (System.currentTimeMillis() - started);
            return new AITestResult(false, "连接失败: " + e.getMessage(), null, duration);
        }
    }

    private List<String> fetchModels(String baseUrl, String apiKey) {
        try {
            String endpoint = normalizeBaseUrl(baseUrl) + "/models";
            HttpRequest req = HttpRequest.newBuilder(URI.create(endpoint))
                    .timeout(Duration.ofSeconds(30))
                    .header("Authorization", "Bearer " + apiKey)
                    .GET()
                    .build();
            HttpResponse<String> response = HttpClient.newHttpClient().send(req, HttpResponse.BodyHandlers.ofString());
            if (response.statusCode() < 200 || response.statusCode() >= 300) {
                throw new IllegalArgumentException("Fetch models failed: " + response.body());
            }
            JsonNode root = objectMapper.readTree(response.body());
            List<String> values = new ArrayList<>();
            JsonNode data = root.path("data");
            if (data.isArray()) {
                for (JsonNode item : data) {
                    String id = item.path("id").asText("");
                    if (!id.isBlank()) {
                        values.add(id);
                    }
                }
            }
            return values;
        } catch (Exception e) {
            throw new IllegalArgumentException("Fetch models failed: " + e.getMessage());
        }
    }

    private String normalizeBaseUrl(String baseUrl) {
        String trimmed = baseUrl == null ? "" : baseUrl.trim();
        if (trimmed.endsWith("/")) {
            trimmed = trimmed.substring(0, trimmed.length() - 1);
        }
        if (!trimmed.endsWith("/v1")) {
            trimmed = trimmed + "/v1";
        }
        return trimmed;
    }

    private AIProvider parseProvider(String value) {
        if (value == null || value.isBlank()) {
            return AIProvider.OPENAI;
        }
        return AIProvider.valueOf(value.trim().toUpperCase());
    }

    private AIConfigResponse toResponse(AIConfig config) {
        return new AIConfigResponse(
                config.getId(),
                config.getName(),
                config.getProvider().name().toLowerCase(),
                config.getBaseUrl(),
                maskApiKey(config.getApiKey()),
                config.getModel(),
                config.getTemperature(),
                config.getMaxTokens(),
                config.getTimeout(),
                config.getActive(),
                config.getLastTestAt(),
                config.getLastTestResult(),
                config.getTotalCalls(),
                config.getTotalTokens(),
                config.getCreatedAt(),
                config.getUpdatedAt()
        );
    }

    private String maskApiKey(String apiKey) {
        if (apiKey == null || apiKey.isBlank()) {
            return "";
        }
        if (apiKey.length() <= 8) {
            return "********";
        }
        return apiKey.substring(0, 4) + "****" + apiKey.substring(apiKey.length() - 4);
    }
}
