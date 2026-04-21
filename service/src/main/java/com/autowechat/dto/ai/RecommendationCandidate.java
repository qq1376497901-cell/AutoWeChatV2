package com.autowechat.dto.ai;

import java.util.List;

public record RecommendationCandidate(
        Long id,
        String text,
        Double styleScore,
        Double sendabilityScore,
        String riskLevel,
        List<String> riskTags
) {
}
