package com.autowechat.dto.ai;

import com.fasterxml.jackson.annotation.JsonProperty;

public record AcceptRecommendationResponse(
        boolean success,
        @JsonProperty("recommendation_id") Long recommendationId
) {
}
