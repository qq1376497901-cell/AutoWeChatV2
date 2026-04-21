package com.autowechat.domain.repository;

import com.autowechat.domain.entity.AIRecommendationUsage;
import java.time.LocalDateTime;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

public interface AIRecommendationUsageRepository extends JpaRepository<AIRecommendationUsage, Long> {

    Optional<AIRecommendationUsage> findFirstByUserIdAndMessageIdAndStyleOrderByGeneratedAtDescIdDesc(
            Long userId,
            Long messageId,
            String style
    );

    long countByAcceptedAtAfter(LocalDateTime start);
}
