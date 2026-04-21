package com.autowechat.dto.ai;

import java.time.LocalDateTime;
import java.util.List;

public record AIPersonaTrainResponse(
        boolean success,
        long personaId,
        int profileVersion,
        int processedMessages,
        int samplePairs,
        Boolean incremental,
        Long lastMessageId,
        List<String> conflictCandidates,
        Integer appliedCorrections,
        LocalDateTime updatedAt
) {
}
