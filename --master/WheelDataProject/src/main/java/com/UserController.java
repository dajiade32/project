package com;

import com.common.ApiResponse;
import com.common.Result;
import com.util.DateTimeUtil;
import com.util.FileUtil;
import com.util.ProcessExecutor;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.domain.Page;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.*;
import org.springframework.http.ResponseEntity;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import javax.servlet.http.HttpSession;
import java.time.Duration;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.*;

/**
 * 用户/车轮控制器（改进版）
 */
@Controller
public class UserController {
    private static final Logger logger = LoggerFactory.getLogger(UserController.class);

    @Autowired
    private UserService userService;

    @Autowired
    private ObjectMapper objectMapper;

    /**
     * 登出
     */
    @GetMapping("/logout")
    public String logout(HttpSession session) {
        logger.info("用户登出");
        session.invalidate();
        return "redirect:/";
    }

    /**
     * 登录页面
     */
    @GetMapping("/")
    public String loginPage() {
        return "login";
    }

    /**
     * 备用登录页面
     */
    @GetMapping("/login-alt")
    public String loginAltPage() {
        return "login_fuben";
    }

    /**
     * 处理登录请求
     */
    @PostMapping("/login")
    public String login(
            @RequestParam String username,
            @RequestParam String password,
            HttpSession session,
            Model model) {

        logger.info("用户登录尝试：username={}", username);

        if (username == null || username.trim().isEmpty() || 
            password == null || password.trim().isEmpty()) {
            model.addAttribute("error", "用户名和密码不能为空");
            return "login";
        }

        try {
            if (userService.validateUser(username, password)) {
                session.setAttribute("loggedIn", true);
                session.setAttribute("username", username);
                logger.info("用户登录成功：username={}", username);
                return "redirect:/wheels";
            } else {
                model.addAttribute("error", "用户名或密码错误");
                logger.warn("用户登录失败：username={}", username);
                return "login";
            }
        } catch (Exception e) {
            logger.error("登录过程中出现异常：", e);
            model.addAttribute("error", "登录过程中出现错误，请稍后重试");
            return "login";
        }
    }

    /**
     * 车轮数据列表页面
     */
    @GetMapping("/wheels")
    public String home(
            Model model,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "10") int size,
            HttpSession session) {

        // 检查用户是否已登录
        if (session.getAttribute("loggedIn") == null) {
            logger.warn("未授权的访问：/wheels");
            return "redirect:/";
        }

        try {
            logger.info("加载车轮列表：page={}, size={}", page, size);
            
            Page<Wheel> wheelPage = userService.findPaginated(page, size);
            model.addAttribute("wheelPage", wheelPage);
            
            // 获取所有车轮并转换为JSON
            List<Wheel> wheels = userService.findAll();
            String wheelsJson = objectMapper.writeValueAsString(wheels);
            model.addAttribute("wheelsJson", wheelsJson);
            
            return "wheels";
        } catch (Exception e) {
            logger.error("加载车轮列表时出现异常：", e);
            model.addAttribute("error", "加载数据失败：" + e.getMessage());
            return "errorPage";
        }
    }

    /**
     * 计算车轮剩余寿命和健康评估
     */
    @PostMapping("/calculate")
    public String calculate(@RequestParam("id") String id, Model model, HttpSession session) {
        if (session.getAttribute("loggedIn") == null) {
            return "redirect:/";
        }

        try {
            logger.info("开始计算车轮寿命：id={}", id);

            // 验证ID
            if (id == null || id.trim().isEmpty()) {
                model.addAttribute("error", "车轮ID不能为空");
                return "errorPage";
            }

            // 获取车轮数据
            Wheel currentWheel = userService.findById(id);
            if (currentWheel == null) {
                logger.warn("未找到车轮：id={}", id);
                model.addAttribute("error", "未找到指定的车轮数据");
                return "errorPage";
            }

            Wheel firstWheel = userService.findFirstByOrderByIdAsc();
            Wheel lastWheel = userService.findFirstByOrderByIdDesc();

            if (firstWheel == null || lastWheel == null) {
                model.addAttribute("error", "数据库中数据不足，无法进行计算");
                return "errorPage";
            }

            // 计算时间差和运行时间
            DateTimeFormatter formatter = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss");
            LocalDateTime currentTime = LocalDateTime.parse(currentWheel.getTime(), formatter);
            LocalDateTime firstTime = LocalDateTime.parse(firstWheel.getTime(), formatter);
            LocalDateTime lastTime = LocalDateTime.parse(lastWheel.getTime(), formatter);

            Duration diffDuration = Duration.between(currentTime, lastTime);
            Duration runtimeDuration = Duration.between(firstTime, currentTime);
            Duration totalDuration = Duration.between(firstTime, lastTime);

            double diffHours = diffDuration.toHours() + diffDuration.getNano() / 1_000_000_000.0;
            double runtime = runtimeDuration.toHours() + runtimeDuration.getNano() / 1_000_000_000.0;
            double totalHours = totalDuration.toHours() + totalDuration.getNano() / 1_000_000_000.0;

            // 模拟三个模型的预测结果
            Random random = new Random();
            double[] remainingLife = new double[3];
            double[] healthIndicator = new double[3];
            List<Double>[] evaluationCurves = new List[3];

            for (int i = 0; i < 3; i++) {
                remainingLife[i] = diffHours + random.nextDouble() * 10;
                healthIndicator[i] = random.nextDouble() * 100;
                evaluationCurves[i] = new ArrayList<>();
                for (int j = 0; j < 10; j++) {
                    evaluationCurves[i].add(random.nextDouble() * 100);
                }
            }

            // 添加基本属性
            model.addAttribute("currentWheel", currentWheel);
            model.addAttribute("runtime", runtime);
            model.addAttribute("totalHours", totalHours);

            // 添加三个模型的数据
            for (int i = 0; i < 3; i++) {
                int modelNum = i + 1;
                model.addAttribute("remainingLife" + modelNum, remainingLife[i]);
                model.addAttribute("remainingDays" + modelNum, remainingLife[i] / 24);
                model.addAttribute("healthIndicator" + modelNum, healthIndicator[i]);
                model.addAttribute("evaluationCurve" + modelNum, evaluationCurves[i]);
            }

            // 执行外部脚本（MATLAB/Python）
            try {
                executeExternalScripts(model);
            } catch (Exception e) {
                logger.warn("执行外部脚本时出现警告：", e);
                // 不中断主流程，继续返回结果
            }

            logger.info("车轮寿命计算完成：id={}", id);
            return "result";

        } catch (Exception e) {
            logger.error("计算车轮寿命时出现异常：", e);
            model.addAttribute("error", "计算过程中出现错误：" + e.getMessage());
            return "errorPage";
        }
    }

    /**
     * 3D可视化
     */
    @PostMapping("/3d")
    public String threeD(
            Model model,
            @RequestParam("id") String id,
            @RequestParam("time") String time,
            @RequestParam("lyhd") String lyhd,
            @RequestParam("lycz") String lycz,
            @RequestParam("tmyz") String tmyz,
            @RequestParam("lwhd") String lwhd,
            @RequestParam("lj") String lj,
            @RequestParam("ncj") String ncj,
            HttpSession session) throws Exception {

        if (session.getAttribute("loggedIn") == null) {
            return "redirect:/";
        }

        logger.info("加载3D可视化：id={}", id);
        
        model.addAttribute("id", id);
        model.addAttribute("time", time);
        model.addAttribute("lyhd", lyhd);
        model.addAttribute("lycz", lycz);
        model.addAttribute("tmyz", tmyz);
        model.addAttribute("lwhd", lwhd);
        model.addAttribute("lj", lj);
        model.addAttribute("ncj", ncj);
        
        return "3d";
    }

    /**
     * 添加新记录
     */
    @PostMapping("/add")
    public String addWheel(
            @RequestParam String id,
            @RequestParam String time,
            @RequestParam double lyhd,
            @RequestParam double lycz,
            @RequestParam double tmyz,
            HttpSession session) {

        if (session.getAttribute("loggedIn") == null) {
            return "redirect:/";
        }

        try {
            logger.info("添加新车轮记录：id={}", id);
            
            // 验证数据
            if (id == null || id.trim().isEmpty()) {
                throw new IllegalArgumentException("车轮ID不能为空");
            }
            if (time == null || time.trim().isEmpty()) {
                throw new IllegalArgumentException("检测时间不能为空");
            }

            String formattedTime = DateTimeUtil.convertTimeFormat(time);
            Wheel wheel = new Wheel(id, formattedTime, lyhd, lycz, tmyz, 0, 0, 0, 0);
            userService.save(wheel);

            logger.info("车轮记录添加成功：id={}", id);
            return "redirect:/wheels";

        } catch (IllegalArgumentException e) {
            logger.warn("添加记录时参数验证失败：{}", e.getMessage());
            return "redirect:/wheels?error=参数错误";
        } catch (Exception e) {
            logger.error("添加车轮记录时出现异常：", e);
            return "redirect:/wheels?error=操作失败";
        }
    }

    /**
     * 编辑记录
     */
    @PostMapping("/edit")
    public String editWheel(
            @RequestParam String id,
            @RequestParam String time,
            @RequestParam double lyhd,
            @RequestParam double lycz,
            @RequestParam double tmyz,
            HttpSession session) {

        if (session.getAttribute("loggedIn") == null) {
            return "redirect:/";
        }

        try {
            logger.info("编辑车轮记录：id={}", id);
            
            String formattedTime = DateTimeUtil.convertTimeFormat(time);
            Wheel updatedWheel = new Wheel(id, formattedTime, lyhd, lycz, tmyz, 0, 0, 0, 0);
            userService.updateWheel(id, updatedWheel);

            logger.info("车轮记录编辑成功：id={}", id);
            return "redirect:/wheels";

        } catch (Exception e) {
            logger.error("编辑车轮记录时出现异常：", e);
            return "redirect:/wheels?error=操作失败";
        }
    }

    /**
     * 删除记录
     */
    @PostMapping("/delete")
    public String deleteWheel(@RequestParam String id, HttpSession session) {
        if (session.getAttribute("loggedIn") == null) {
            return "redirect:/";
        }

        try {
            logger.info("删除车轮记录：id={}", id);
            userService.deleteById(id);
            logger.info("车轮记录删除成功：id={}", id);
            return "redirect:/wheels";

        } catch (Exception e) {
            logger.error("删除车轮记录时出现异常：", e);
            return "redirect:/wheels?error=删除失败";
        }
    }

    /**
     * REST API: 获取车轮列表（JSON）
     */
    @GetMapping("/api/wheels")
    @ResponseBody
    public ApiResponse<List<Wheel>> getWheels(HttpSession session) {
        if (session.getAttribute("loggedIn") == null) {
            return ApiResponse.error(401, "未授权");
        }

        try {
            List<Wheel> wheels = userService.findAll();
            return ApiResponse.success(wheels);
        } catch (Exception e) {
            logger.error("获取车轮列表失败：", e);
            return ApiResponse.error(500, "获取数据失败");
        }
    }

    /**
     * REST API: 根据ID获取车轮
     */
    @GetMapping("/api/wheels/{id}")
    @ResponseBody
    public ApiResponse<Wheel> getWheelById(@PathVariable String id, HttpSession session) {
        if (session.getAttribute("loggedIn") == null) {
            return ApiResponse.error(401, "未授权");
        }

        try {
            Wheel wheel = userService.findById(id);
            if (wheel == null) {
                return ApiResponse.error(404, "车轮不存在");
            }
            return ApiResponse.success(wheel);
        } catch (Exception e) {
            logger.error("获取车轮失败：", e);
            return ApiResponse.error(500, "获取数据失败");
        }
    }

    /**
     * 执行外部脚本（MATLAB和Python）
     */
    private void executeExternalScripts(Model model) throws Exception {
        try {
            // 执行MATLAB脚本
            logger.info("执行MATLAB脚本");
            String matlabOutput = ProcessExecutor.executeMatlabScript(
                "G:/WheelDataProject/code/Matlab/Main1_for_pre.m");
            
            if (FileUtil.fileExists("G:/WheelDataProject/code/Matlab/prediction_results.txt")) {
                String predictionResult = FileUtil.readFile(
                    "G:/WheelDataProject/code/Matlab/prediction_results.txt");
                model.addAttribute("prediction_result", predictionResult);
            }

            // 执行Python脚本
            logger.info("执行Python脚本");
            String pythonOutput = ProcessExecutor.executePythonScript(
                "G:/WheelDataProject/code/Python/inference.py");
            
            if (FileUtil.fileExists("G:/WheelDataProject/code/Python/inference_results.txt")) {
                String inferenceResult = FileUtil.readFile(
                    "G:/WheelDataProject/code/Python/inference_results.txt");
                model.addAttribute("inference_result", inferenceResult);
            }

        } catch (Exception e) {
            logger.warn("执行外部脚本失败：", e);
            throw e;
        }
    }
}
