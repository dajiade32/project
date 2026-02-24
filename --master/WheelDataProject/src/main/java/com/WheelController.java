package com;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.IOException;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.time.Duration;
import java.util.Random;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
// import com.mathworks.engine.MatlabEngine; // commented out - not used
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Controller;
import org.springframework.stereotype.Service;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.*;
//import com.mathworks.engine.*;
import java.util.*;
import org.springframework.http.ResponseEntity;
// import org.python.util.PythonInterpreter; // commented out - not used
// import org.python.core.*; // commented out - not used

import javax.servlet.http.HttpSession;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.text.ParseException;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Random;

// This controller is not used in the project. All functionality is handled by UserController.
/*
@Controller
public class WheelController {

    @Autowired
    private UserService wheelService;  // 你自己的 Service

    // 1) 首页分页列表
    @GetMapping("/")
    public String viewHomePage(
            Model model,
            @RequestParam(value = "page", defaultValue = "0") int page
    ) {
        int pageSize = 10;  // 每页显示多少条，你可以改
        Page<Wheel> wheelPage = wheelService.findAll(PageRequest.of(page, pageSize));
        model.addAttribute("wheelPage", wheelPage);
        return "index";  // 对应 templates/index.html
    }

    // 2) 添加新记录
    @PostMapping("/add")
    public String addWheel(Wheel wheel) {
        wheelService.save(wheel);
        return "redirect:/";
    }

    // 3) 编辑记录
    @PostMapping("/edit")
    public String editWheel(
            @RequestParam Long id,
            @RequestParam String time,
            @RequestParam Double lyhd,
            @RequestParam Double lycz,
            @RequestParam Double tmyz
    ) {
        Wheel w = wheelService.findById(id);
        w.setTime(time);
        w.setLyhd(lyhd);
        w.setLycz(lycz);
        w.setTmyz(tmyz);
        wheelService.save(w);
        return "redirect:/";
    }

    // 4) 删除记录
    @PostMapping("/delete")
    public String deleteWheel(@RequestParam Long id) {
        wheelService.deleteById(id);
        return "redirect:/";
    }
}
*/
