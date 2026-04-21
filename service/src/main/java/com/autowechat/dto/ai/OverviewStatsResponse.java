package com.autowechat.dto.ai;

public record OverviewStatsResponse(
        int todayConversations,
        int aiRecommendationsUsed,
        int pendingFollowups
) {
}
