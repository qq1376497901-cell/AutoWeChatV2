package com.autowechat.dto.ai;

import com.fasterxml.jackson.annotation.JsonAlias;
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;

public record AIPersonaTrainRequest(
        @JsonProperty("contact_id")
        @JsonAlias("contactId")
        Long contactId,
        String scope,
        @JsonProperty("max_messages")
        @JsonAlias("maxMessages")
        @Min(50) @Max(20000) Integer maxMessages,
        @JsonProperty("min_reply_length")
        @JsonAlias("minReplyLength")
        @Min(1) @Max(50) Integer minReplyLength,
        Boolean rebuild
) {
}
