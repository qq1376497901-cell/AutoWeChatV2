package com.autowechat.service;

import com.autowechat.dto.ai.AIConfigCreateRequest;
import com.autowechat.dto.ai.AIConfigListResponse;
import com.autowechat.dto.ai.AIConfigResponse;
import com.autowechat.dto.ai.AIConfigUpdateRequest;
import com.autowechat.dto.ai.AIModelsRequest;
import com.autowechat.dto.ai.AIModelsResponse;
import com.autowechat.dto.ai.AITestRequest;
import com.autowechat.dto.ai.AITestResult;

public interface AIConfigService {

    AIConfigListResponse list();

    AIConfigResponse get(Long configId);

    AIConfigResponse create(AIConfigCreateRequest request);

    AIConfigResponse update(Long configId, AIConfigUpdateRequest request);

    void delete(Long configId);

    void activate(Long configId);

    AITestResult test(AITestRequest request);

    AITestResult testSaved(Long configId);

    AIModelsResponse models(AIModelsRequest request);
}
