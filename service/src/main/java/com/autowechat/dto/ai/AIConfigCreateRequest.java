package com.autowechat.dto.ai;

import com.fasterxml.jackson.annotation.JsonAlias;
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record AIConfigCreateRequest(
        @NotBlank String name,
        @NotBlank String provider,
        @JsonProperty("base_url")
        @JsonAlias("baseUrl")
        @NotBlank String baseUrl,
        @JsonProperty("api_key")
        @JsonAlias("apiKey")
        @NotBlank String apiKey,
        @NotBlank String model,
        @NotNull @Min(0) @Max(2) Double temperature,
        @JsonProperty("max_tokens")
        @JsonAlias("maxTokens")
        @NotNull @Min(1) Integer maxTokens,
        @NotNull @Min(1) Integer timeout
) {
}
