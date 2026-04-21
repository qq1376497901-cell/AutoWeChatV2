package com.autowechat.dto.contact;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;

public record ContactListResponse(
        List<ContactView> items,
        long total,
        int page,
        @JsonProperty("page_size") int pageSize
) {
}
