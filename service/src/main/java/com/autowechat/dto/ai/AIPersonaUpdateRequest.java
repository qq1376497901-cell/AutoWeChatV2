package com.autowechat.dto.ai;

import com.fasterxml.jackson.annotation.JsonAlias;
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;

public record AIPersonaUpdateRequest(
        String name,
        String icon,
        String description,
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
