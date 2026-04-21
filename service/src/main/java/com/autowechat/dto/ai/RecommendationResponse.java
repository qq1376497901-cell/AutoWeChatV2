package com.autowechat.dto.ai;

import java.util.List;
import java.util.Map;

public record RecommendationResponse(
        List<String> recommendations,
        List<RecommendationCandidate> candidates,
        String mode,
        Boolean needsHumanConfirm,
        Boolean autoSent,
        String model,
        Map<String, Integer> usage,
        List<Long> recommendationIds
) {
}
