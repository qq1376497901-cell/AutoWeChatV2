package com.autowechat.dto.ai;

import java.time.LocalDateTime;
import java.util.Map;

public record AIPersonaCorrectionResponse(
        boolean success,
        Long personaId,
        Long contactId,
        Integer profileVersion,
        Integer correctionsCount,
        Map<String, Object> correction,
        LocalDateTime updatedAt
) {
}
