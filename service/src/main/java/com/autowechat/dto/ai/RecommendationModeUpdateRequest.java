package com.autowechat.dto.ai;

import com.fasterxml.jackson.annotation.JsonAlias;
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

public record RecommendationModeUpdateRequest(
        @JsonProperty("contact_id")
        @JsonAlias("contactId")
        Long contactId,
        @NotBlank String mode,
        Boolean enabled,
        @JsonProperty("confidence_threshold")
        @JsonAlias("confidenceThreshold")
        @Min(0) @Max(1) Double confidenceThreshold,
        @JsonProperty("cooldown_seconds")
        @JsonAlias("cooldownSeconds")
        @Min(0) Integer cooldownSeconds,
        @JsonProperty("allow_auto_send")
        @JsonAlias("allowAutoSend")
        Boolean allowAutoSend
) {
}
