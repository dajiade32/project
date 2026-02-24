package com;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Page;
import java.util.List;
import java.util.Optional;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/**
 * 车轮数据服务层（改进版）
 */
@Service
@Transactional
public class UserService {
    private static final Logger logger = LoggerFactory.getLogger(UserService.class);

    @Autowired
    private UserRepository userRepository;

    /**
     * 验证用户（硬编码方式，生产环境应使用数据库）
     */
    public boolean validateUser(String username, String password) {
        if (username == null || username.isEmpty() || password == null || password.isEmpty()) {
            return false;
        }
        // TODO: 实际应用应从数据库验证，并使用加密密码对比
        return "admin".equals(username) && "123".equals(password);
    }

    /**
     * 获取所有车轮数据
     */
    public List<Wheel> findAll() {
        logger.info("获取所有车轮数据");
        return userRepository.findAll();
    }

    /**
     * 分页查询车轮数据
     */
    public Page<Wheel> findPaginated(int pageNo, int pageSize) {
        logger.info("分页查询：pageNo={}, pageSize={}", pageNo, pageSize);
        Sort sort = Sort.by(Sort.Order.asc("no"));
        Pageable pageable = PageRequest.of(pageNo, pageSize, sort);
        return userRepository.findAll(pageable);
    }

    /**
     * 根据ID查询车轮数据
     */
    public Wheel findById(String id) {
        if (id == null || id.trim().isEmpty()) {
            throw new IllegalArgumentException("车轮ID不能为空");
        }
        logger.info("根据ID查询车轮：id={}", id);
        return userRepository.findWheelById(id);
    }

    /**
     * 获取第一条记录（按时间升序）
     */
    public Wheel findFirstByOrderByIdAsc() {
        logger.info("获取第一条车轮记录");
        return userRepository.findFirstByOrderByIdAsc();
    }

    /**
     * 获取最后一条记录（按时间降序）
     */
    public Wheel findFirstByOrderByIdDesc() {
        logger.info("获取最后一条车轮记录");
        return userRepository.findFirstByOrderByIdDesc();
    }

    /**
     * 保存或更新车轮数据
     */
    public Wheel save(Wheel wheel) {
        if (wheel == null) {
            throw new IllegalArgumentException("车轮数据不能为空");
        }
        logger.info("保存车轮数据：id={}", wheel.getId());
        return userRepository.save(wheel);
    }

    /**
     * 根据ID查询车轮
     */
    public Wheel findWheelById(String id) {
        if (id == null || id.trim().isEmpty()) {
            throw new IllegalArgumentException("车轮ID不能为空");
        }
        return userRepository.findWheelById(id);
    }

    /**
     * 更新车轮数据
     */
    public Wheel updateWheel(String id, Wheel updatedWheel) {
        if (id == null || id.trim().isEmpty()) {
            throw new IllegalArgumentException("车轮ID不能为空");
        }
        if (updatedWheel == null) {
            throw new IllegalArgumentException("更新的车轮数据不能为空");
        }

        logger.info("更新车轮数据：id={}", id);
        Wheel existingWheel = findWheelById(id);
        if (existingWheel == null) {
            logger.warn("车轮不存在：id={}", id);
            throw new RuntimeException("找不到要更新的车轮数据");
        }

        existingWheel.setTime(updatedWheel.getTime());
        existingWheel.setLyhd(updatedWheel.getLyhd());
        existingWheel.setLycz(updatedWheel.getLycz());
        existingWheel.setTmyz(updatedWheel.getTmyz());
        existingWheel.setLwhd(updatedWheel.getLwhd());
        existingWheel.setLj(updatedWheel.getLj());
        existingWheel.setNcj(updatedWheel.getNcj());
        
        return save(existingWheel);
    }

    /**
     * 根据ID删除车轮数据
     */
    public void deleteById(String id) {
        if (id == null || id.trim().isEmpty()) {
            throw new IllegalArgumentException("车轮ID不能为空");
        }

        logger.info("删除车轮数据：id={}", id);
        Wheel wheel = findWheelById(id);
        if (wheel != null) {
            userRepository.deleteById(wheel.getNo());
            logger.info("车轮数据已删除：id={}", id);
        } else {
            logger.warn("要删除的车轮不存在：id={}", id);
        }
    }

    /**
     * 统计车轮总数
     */
    public long countAll() {
        return userRepository.count();
    }
}
