package com.autowechat.dto.message;

import com.fasterxml.jackson.annotation.JsonAlias;
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

public record MessageSyncRequest(
        @JsonProperty("talker_wxid")
        @JsonAlias("talkerWxid")
        @NotBlank String talkerWxid,
        @JsonProperty("time_start")
        @JsonAlias("timeStart")
        String timeStart,
        @JsonProperty("time_end")
        @JsonAlias("timeEnd")
        String timeEnd,
        @Min(1)
        @Max(10000)
        Integer limit
) {
    public int resolvedLimit() {
        return limit == null ? 100 : limit;
    }
}

