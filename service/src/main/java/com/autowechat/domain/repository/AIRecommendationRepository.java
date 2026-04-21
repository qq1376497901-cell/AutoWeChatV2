package com.autowechat.domain.repository;

import com.autowechat.domain.entity.AIRecommendation;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

public interface AIRecommendationRepository extends JpaRepository<AIRecommendation, Long> {

    List<AIRecommendation> findByUserIdAndMessageIdOrderByIdAsc(Long userId, Long messageId);

    List<AIRecommendation> findTop20ByUserIdAndMessageIdOrderByIdDesc(Long userId, Long messageId);
}
