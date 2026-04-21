package com.autowechat.dto.ai;

public record RecommendationModeResponse(
        Long contactId,
        String mode,
        Boolean enabled,
        Double confidenceThreshold,
        Integer cooldownSeconds,
        Boolean allowAutoSend,
        String source
) {
}
