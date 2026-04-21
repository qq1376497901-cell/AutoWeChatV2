package com.autowechat.controller;

import com.autowechat.domain.entity.Message;
import com.autowechat.domain.repository.MessageRepository;
import com.autowechat.dto.common.ActionResult;
import com.autowechat.dto.message.MessageListResponse;
import com.autowechat.dto.message.MessageSyncRequest;
import com.autowechat.dto.message.MessageSyncResponse;
import com.autowechat.dto.message.MessageView;
import com.autowechat.service.MessageSyncService;
import com.fasterxml.jackson.databind.JsonNode;
import jakarta.validation.Valid;
import java.util.List;
import org.springframework.data.domain.PageRequest;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/messages")
public class MessageController {

    private final MessageRepository messageRepository;
    private final MessageSyncService messageSyncService;

    public MessageController(MessageRepository messageRepository, MessageSyncService messageSyncService) {
        this.messageRepository = messageRepository;
        this.messageSyncService = messageSyncService;
    }

    /**
     * 分页查询指定会话的消息列表。
     */
    @GetMapping("/{talkerId}")
    public MessageListResponse listMessages(
            @PathVariable Long talkerId,
            @RequestParam(defaultValue = "1") int page,
            @RequestParam(name = "page_size", defaultValue = "50") int pageSize
    ) {
        int safePage = Math.max(1, page);
        int safePageSize = Math.max(1, pageSize);
        List<Message> rows = messageRepository.findByTalkerIdOrderByMsgTimeDescIdDesc(
                talkerId,
                PageRequest.of(safePage - 1, safePageSize)
        );
        long total = messageRepository.countByTalkerId(talkerId);
        boolean hasMore = (long) safePage * safePageSize < total;
        List<MessageView> items = rows.stream()
                .map(this::toMessageView)
                .toList();
        return new MessageListResponse(items, total, hasMore);
    }

    /**
     * 同步指定会话时间范围内的消息。
     */
    @PostMapping("/sync")
    public MessageSyncResponse syncMessages(@Valid @RequestBody MessageSyncRequest request) {
        return messageSyncService.syncMessages(request);
    }

    /**
     * 批量同步所有会话消息（当前为迁移阶段占位实现）。
     */
    @PostMapping("/sync-all")
    public ActionResult syncAllMessages(@RequestBody(required = false) JsonNode request) {
        return new ActionResult(true, "Java migration phase: batch sync endpoint placeholder", request);
    }

    private MessageView toMessageView(Message row) {
        return new MessageView(
                row.getId(),
                row.getWechatSeq(),
                row.getTalkerWxid(),
                row.getSenderWxid(),
                row.getSenderName(),
                row.getSelf(),
                row.getMsgType(),
                row.getContent(),
                row.getMsgTime(),
                row.getRead()
        );
    }
}
