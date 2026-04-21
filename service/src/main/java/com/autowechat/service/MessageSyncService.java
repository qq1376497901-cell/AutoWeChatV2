package com.autowechat.service;

import com.autowechat.dto.message.MessageSyncRequest;
import com.autowechat.dto.message.MessageSyncResponse;

public interface MessageSyncService {
    MessageSyncResponse syncMessages(MessageSyncRequest request);
}

