package com.autowechat.service;

import java.util.Map;

public interface AIChatCallService {

    AIChatCallResult call(AIChatCallRequest request);

    record AIChatCallRequest(
            String scene,
            Long configId,
            String provider,
            String model,
            String baseUrl,
            String apiKey,
            String systemPrompt,
            String userPrompt,
            Double temperature,
            Integer maxTokens,
            Integer timeoutSeconds,
            Map<String, Object> requestBody
    ) {
    }

    record AIChatCallResult(
            boolean success,
            String traceId,
            String content,
            String errorMessage
    ) {
    }
}
