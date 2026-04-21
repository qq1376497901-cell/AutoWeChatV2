package com.autowechat.dto.contact;

import com.fasterxml.jackson.annotation.JsonProperty;

public record ContactCleanupResponse(
        @JsonProperty("deleted_count") int deletedCount
) {
}
