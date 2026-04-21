package com.autowechat.dto.ai;

import com.fasterxml.jackson.annotation.JsonAlias;
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record AIPersonaCorrectionRequest(
        @JsonProperty("contact_id")
        @JsonAlias("contactId")
        Long contactId,
        String scope,
        @JsonProperty("field_path")
        @JsonAlias("fieldPath")
        @NotBlank String fieldPath,
        @JsonProperty("old_value")
        @JsonAlias("oldValue")
        Object oldValue,
        @JsonProperty("new_value")
        @JsonAlias("newValue")
        @NotNull Object newValue,
        @JsonProperty("source_text")
        @JsonAlias("sourceText")
        String sourceText
) {
}
