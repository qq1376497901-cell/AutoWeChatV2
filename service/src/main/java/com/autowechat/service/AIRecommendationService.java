package com.autowechat.service;

import com.autowechat.dto.ai.AcceptRecommendationRequest;
import com.autowechat.dto.ai.AcceptRecommendationResponse;
import com.autowechat.dto.ai.ChatStatsResponse;
import com.autowechat.dto.ai.FollowupRemindersResponse;
import com.autowechat.dto.ai.OverviewStatsResponse;
import com.autowechat.dto.ai.RecommendationModeResponse;
import com.autowechat.dto.ai.RecommendationModeUpdateRequest;
import com.autowechat.dto.ai.RecommendationRequest;
import com.autowechat.dto.ai.RecommendationResponse;

public interface AIRecommendationService {

    RecommendationResponse generate(RecommendationRequest request);

    AcceptRecommendationResponse accept(Long recommendationId, AcceptRecommendationRequest request);

    RecommendationModeResponse setMode(RecommendationModeUpdateRequest request);

    RecommendationModeResponse getMode(Long contactId);

    ChatStatsResponse getChatStats(Long contactId, String timeRange);

    OverviewStatsResponse getOverviewStats();

    FollowupRemindersResponse getFollowupReminders();
}
