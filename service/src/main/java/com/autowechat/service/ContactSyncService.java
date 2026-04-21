package com.autowechat.service;

import com.autowechat.dto.contact.ContactCleanupResponse;
import com.autowechat.dto.contact.ContactSyncResponse;
import java.util.List;

public interface ContactSyncService {
    ContactSyncResponse syncContacts();

    ContactCleanupResponse cleanupStaleContacts(List<String> keepUserNames);
}
