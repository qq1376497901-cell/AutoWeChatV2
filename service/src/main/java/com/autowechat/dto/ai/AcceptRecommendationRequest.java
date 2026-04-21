package com.autowechat.dto.ai;

import com.fasterxml.jackson.annotation.JsonAlias;
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.Min;

public record AcceptRecommendationRequest(
        @JsonProperty("selected_index")
        @JsonAlias("selectedIndex")
        @Min(0) Integer selectedIndex,
        @JsonProperty("send_now")
        @JsonAlias("sendNow")
        Boolean sendNow,
        @JsonProperty("edited_text")
        @JsonAlias("editedText")
        String editedText,
        @JsonProperty("dry_run")
        @JsonAlias("dryRun")
        Boolean dryRun
) {
}
