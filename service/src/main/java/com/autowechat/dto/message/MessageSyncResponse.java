package com.autowechat.dto.message;

import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.databind.JsonNode;
import java.util.List;

public record MessageSyncResponse(
        @JsonProperty("synced_count") int syncedCount,
        List<JsonNode> messages
) {
}

