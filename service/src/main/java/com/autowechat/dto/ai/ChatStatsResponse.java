package com.autowechat.dto.ai;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;

public record ChatStatsResponse(
        @JsonProperty("conversation_count") int conversationCount,
        @JsonProperty("total_messages") int totalMessages,
        @JsonProperty("self_initiated") int selfInitiated,
        @JsonProperty("other_initiated") int otherInitiated,
        List<String> keywords
) {
}
