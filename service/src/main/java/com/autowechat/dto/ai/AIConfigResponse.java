package com.autowechat.dto.ai;

import java.time.LocalDateTime;

public record AIConfigResponse(
        Long id,
        String name,
        String provider,
        String baseUrl,
        String apiKey,
        String model,
        Double temperature,
        Integer maxTokens,
        Integer timeout,
        Boolean isActive,
        LocalDateTime lastTestAt,
        String lastTestResult,
        Integer totalCalls,
        Integer totalTokens,
        LocalDateTime createdAt,
        LocalDateTime updatedAt
) {
}
