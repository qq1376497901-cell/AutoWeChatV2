package com.autowechat.dto.ai;

import com.fasterxml.jackson.annotation.JsonAlias;
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.NotBlank;
import java.util.List;

public record AIPersonaCreateRequest(
        @NotBlank String name,
        String icon,
        @NotBlank String description,
        @JsonProperty("tone_examples")
        @JsonAlias("toneExamples")
        List<String> toneExamples,
        @JsonProperty("do_list")
        @JsonAlias("doList")
        List<String> doList,
        @JsonProperty("dont_list")
        @JsonAlias("dontList")
        List<String> dontList
) {
}
