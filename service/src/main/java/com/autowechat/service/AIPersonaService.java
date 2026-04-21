package com.autowechat.service;

import com.autowechat.dto.ai.AIPersonaCorrectionRequest;
import com.autowechat.dto.ai.AIPersonaCorrectionResponse;
import com.autowechat.dto.ai.AIPersonaCreateRequest;
import com.autowechat.dto.ai.AIPersonaListResponse;
import com.autowechat.dto.ai.AIPersonaProfileResponse;
import com.autowechat.dto.ai.AIPersonaResponse;
import com.autowechat.dto.ai.AIPersonaTrainRequest;
import com.autowechat.dto.ai.AIPersonaTrainResponse;
import com.autowechat.dto.ai.AIPersonaUpdateRequest;

public interface AIPersonaService {

    AIPersonaListResponse list();

    AIPersonaResponse create(AIPersonaCreateRequest request);

    AIPersonaResponse update(Long personaId, AIPersonaUpdateRequest request);

    void delete(Long personaId);

    void activate(Long personaId);

    AIPersonaTrainResponse train(Long personaId, AIPersonaTrainRequest request);

    AIPersonaCorrectionResponse addCorrection(Long personaId, AIPersonaCorrectionRequest request);

    AIPersonaProfileResponse getProfile(Long personaId, Long contactId);

    void deleteProfile(Long personaId, Long contactId);
}
