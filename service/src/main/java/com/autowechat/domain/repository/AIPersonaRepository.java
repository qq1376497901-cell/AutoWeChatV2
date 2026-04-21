package com.autowechat.domain.repository;

import com.autowechat.domain.entity.AIPersona;
import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;

public interface AIPersonaRepository extends JpaRepository<AIPersona, Long> {

    List<AIPersona> findAllByOrderByIsPresetDescCreatedAtAsc();

    Optional<AIPersona> findFirstByIsActiveTrueOrderByUpdatedAtDescIdDesc();

    @Modifying
    @Query("update AIPersona p set p.isActive = false")
    void deactivateAll();
}
