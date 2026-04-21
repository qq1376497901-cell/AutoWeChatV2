package com.autowechat.dto.ai;

import com.fasterxml.jackson.annotation.JsonAlias;
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.NotBlank;

public record AIModelsRequest(
        @JsonProperty("base_url")
        @JsonAlias("baseUrl")
        @NotBlank String baseUrl,
        @JsonProperty("api_key")
        @JsonAlias("apiKey")
        @NotBlank String apiKey
) {
}
