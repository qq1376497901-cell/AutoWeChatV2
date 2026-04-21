package com.autowechat.controller;

import com.autowechat.dto.ai.AcceptRecommendationRequest;
import com.autowechat.dto.ai.AcceptRecommendationResponse;
import com.autowechat.dto.ai.ChatStatsResponse;
import com.autowechat.dto.ai.FollowupRemindersResponse;
import com.autowechat.dto.ai.OverviewStatsResponse;
import com.autowechat.dto.ai.RecommendationModeResponse;
import com.autowechat.dto.ai.RecommendationModeUpdateRequest;
import com.autowechat.dto.ai.RecommendationRequest;
import com.autowechat.dto.ai.RecommendationResponse;
import com.autowechat.service.AIRecommendationService;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/ai")
public class AIController {

    private final AIRecommendationService aiRecommendationService;

    public AIController(AIRecommendationService aiRecommendationService) {
        this.aiRecommendationService = aiRecommendationService;
    }

    /**
     * 生成 AI 回复推荐候选。
     */
    @PostMapping("/recommendations")
    public RecommendationResponse generateRecommendations(@Valid @RequestBody RecommendationRequest request) {
        return aiRecommendationService.generate(request);
    }

    /**
     * 接受指定推荐并记录采纳结果。
     */
    @PostMapping("/recommendations/{recommendationId}/accept")
    public AcceptRecommendationResponse acceptRecommendation(
            @PathVariable Long recommendationId,
            @Valid @RequestBody AcceptRecommendationRequest request
    ) {
        return aiRecommendationService.accept(recommendationId, request);
    }

    /**
     * 设置推荐模式（推荐 / 半自动 / 自动）。
     */
    @PostMapping("/recommendations/mode")
    public RecommendationModeResponse setRecommendationMode(@Valid @RequestBody RecommendationModeUpdateRequest request) {
        return aiRecommendationService.setMode(request);
    }

    /**
     * 获取推荐模式配置，支持按联系人读取。
     */
    @GetMapping("/recommendations/mode")
    public RecommendationModeResponse getRecommendationMode(@RequestParam(name = "contact_id", required = false) Long contactId) {
        return aiRecommendationService.getMode(contactId);
    }

    /**
     * 获取指定联系人的聊天统计。
     */
    @GetMapping("/chat-stats/{contactId}")
    public ChatStatsResponse getChatStats(
            @PathVariable Long contactId,
            @RequestParam(name = "time_range", defaultValue = "7days") String timeRange
    ) {
        return aiRecommendationService.getChatStats(contactId, timeRange);
    }

    /**
     * 获取 AI 总览统计（今日会话、推荐使用量等）。
     */
    @GetMapping("/overview-stats")
    public OverviewStatsResponse getOverviewStats() {
        return aiRecommendationService.getOverviewStats();
    }

    /**
     * 获取待跟进提醒列表。
     */
    @GetMapping("/followup-reminders")
    public FollowupRemindersResponse getFollowupReminders() {
        return aiRecommendationService.getFollowupReminders();
    }
}
