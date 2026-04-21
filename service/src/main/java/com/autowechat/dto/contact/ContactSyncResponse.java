package com.autowechat.dto.contact;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;

public record ContactSyncResponse(
        @JsonProperty("synced_count") int syncedCount,
        @JsonProperty("cleanup_candidate_count") int cleanupCandidateCount,
        List<WechatContactPayload> contacts
) {
}
