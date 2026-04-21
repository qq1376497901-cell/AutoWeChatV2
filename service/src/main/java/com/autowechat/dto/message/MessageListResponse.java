package com.autowechat.dto.message;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;

public record MessageListResponse(
        List<MessageView> items,
        long total,
        @JsonProperty("has_more") boolean hasMore
) {
}

