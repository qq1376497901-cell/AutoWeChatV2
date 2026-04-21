package com.autowechat.dto.ai;

import java.time.LocalDateTime;
import java.util.Map;

public record AIPersonaProfileResponse(
        Long personaId,
        Long contactId,
        Integer profileVersion,
        Map<String, Object> summary,
        Integer sourceMessageCount,
        Integer samplePairs,
        LocalDateTime updatedAt
) {
}
