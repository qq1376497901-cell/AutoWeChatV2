package com.autowechat.domain.repository;

import com.autowechat.domain.entity.AIConfig;
import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;

public interface AIConfigRepository extends JpaRepository<AIConfig, Long> {

    List<AIConfig> findAllByOrderByIsActiveDescCreatedAtDesc();

    Optional<AIConfig> findFirstByIsActiveTrueOrderByUpdatedAtDescIdDesc();

    @Modifying
    @Query("update AIConfig c set c.isActive = false")
    void deactivateAll();
}
