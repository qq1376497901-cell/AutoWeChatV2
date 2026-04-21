package com.autowechat.domain.repository;

import com.autowechat.domain.entity.AIRecommendationMode;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

public interface AIRecommendationModeRepository extends JpaRepository<AIRecommendationMode, Long> {

    Optional<AIRecommendationMode> findFirstByContactIdOrderByUpdatedAtDescIdDesc(Long contactId);

    Optional<AIRecommendationMode> findFirstByContactIdIsNullOrderByUpdatedAtDescIdDesc();
}
