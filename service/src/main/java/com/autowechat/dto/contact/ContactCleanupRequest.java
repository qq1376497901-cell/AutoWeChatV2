package com.autowechat.dto.contact;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;

public record ContactCleanupRequest(
        @JsonProperty("keep_user_names") List<String> keepUserNames
) {
}
