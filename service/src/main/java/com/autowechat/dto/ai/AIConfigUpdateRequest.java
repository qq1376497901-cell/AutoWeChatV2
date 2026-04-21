package com.autowechat.dto.ai;

import com.fasterxml.jackson.annotation.JsonAlias;
import com.fasterxml.jackson.annotation.JsonProperty;

public record AIConfigUpdateRequest(
        String name,
        String provider,
        @JsonProperty("base_url")
        @JsonAlias("baseUrl")
        String baseUrl,
        @JsonProperty("api_key")
        @JsonAlias("apiKey")
        String apiKey,
        String model,
        Double temperature,
        @JsonProperty("max_tokens")
        @JsonAlias("maxTokens")
        Integer maxTokens,
        Integer timeout
) {
}
