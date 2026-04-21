package com.autowechat.domain.repository;

import com.autowechat.domain.entity.WechatUser;
import com.autowechat.domain.enums.UserType;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface WechatUserRepository extends JpaRepository<WechatUser, Long> {
    Optional<WechatUser> findFirstByUserName(String userName);
    List<WechatUser> findByUserNameIn(List<String> userNames);
    @Query("""
            select u from WechatUser u
            where u.userType = :userType
              and (u.userName like :personPrefix or u.userName like :officialPrefix)
              and u.userName not like :chatroomSuffix
            """)
    List<WechatUser> findPersonContacts(
            @Param("userType") UserType userType,
            @Param("personPrefix") String personPrefix,
            @Param("officialPrefix") String officialPrefix,
            @Param("chatroomSuffix") String chatroomSuffix
    );

    @Modifying
    @Query("delete from WechatUser u where u.id in :ids")
    int deleteByIdIn(@Param("ids") List<Long> ids);

    @Query("""
            select u from WechatUser u
            where u.lastMsgTime is not null
              and u.lastMsgTime <= :before
            order by u.lastMsgTime asc
            """)
    List<WechatUser> findFollowupCandidates(@Param("before") LocalDateTime before);
}
