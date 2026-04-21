package com.autowechat.dto.ai;

import com.fasterxml.jackson.annotation.JsonAlias;
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;

public record RecommendationRequest(
        @JsonProperty("contact_id")
        @JsonAlias("contactId")
        @NotNull Long contactId,
        String style,
        @JsonProperty("custom_prompt")
        @JsonAlias("customPrompt")
        String customPrompt,
        @JsonProperty("context_count")
        @JsonAlias("contextCount")
        @Min(1) @Max(30) Integer contextCount,
        String mode,
        @JsonProperty("candidate_count")
        @JsonAlias("candidateCount")
        @Min(1) @Max(5) Integer candidateCount,
        @JsonProperty("need_scores")
        @JsonAlias("needScores")
        Boolean needScores,
        @JsonProperty("preview_only")
        @JsonAlias("previewOnly")
        Boolean previewOnly
) {
}
