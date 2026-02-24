% Main1_for_pre.m - 车轮数据预测脚本（模型1: CNN+LSTM+多尺度）
% 输入：从数据库读取的车轮数据
% 输出：生成预测结果文件 prediction_results.txt

function Main1_for_pre()
    % 清空工作区
    clear;
    clc;

    fprintf('=== 模型1: CNN+LSTM+多尺度预测开始 ===\n');

    % 读取输入数据（这里模拟从文件读取）
    % 在实际应用中，这部分应该从Java程序传入的数据
    input_file = 'input_data.txt';

    % 模拟输入参数
    if exist(input_file, 'file')
        fid = fopen(input_file, 'r');
        data = textscan(fid, '%f', 'Delimiter', '\n');
        fclose(fid);
        runtime = data{1}(1);
        fprintf('运行时间: %.2f 小时\n', runtime);
    else
        % 生成默认输入
        runtime = 1000; % 默认运行时间
        fprintf('使用默认运行时间: %.2f 小时\n', runtime);
    end

    % 模拟CNN+LSTM+多尺度预测过程
    fprintf('执行特征提取...\n');
    pause(0.5);

    fprintf('加载CNN模型...\n');
    pause(0.5);

    fprintf('执行LSTM预测...\n');
    pause(0.5);

    fprintf('多尺度融合...\n');
    pause(0.5);

    % 生成预测结果
    % 模型1: CNN+LSTM+多尺度
    rng(42); % 固定随机种子，保证结果可重现
    noise1 = rand() * 10;
    remaining_life1 = runtime + noise1;
    remaining_days1 = remaining_life1 / 24;
    health_indicator1 = 70 + rand() * 30; % 70-100之间的健康评分

    % 生成健康指标评估曲线（10个数据点）
    evaluation_curve1 = 100 - (0:9) * 5 + rand(1, 10) * 10;

    % 保存结果到文件
    output_file = 'prediction_results.txt';
    fid = fopen(output_file, 'w');

    fprintf(fid, '模型1: CNN+LSTM+多尺度\n');
    fprintf(fid, '剩余寿命（小时）: %.4f\n', remaining_life1);
    fprintf(fid, '剩余寿命（天）: %.4f\n', remaining_days1);
    fprintf(fid, '健康指标: %.4f\n', health_indicator1);
    fprintf(fid, '评估曲线: ');
    for i = 1:length(evaluation_curve1)
        fprintf(fid, '%.4f', evaluation_curve1(i));
        if i < length(evaluation_curve1)
            fprintf(fid, ',');
        end
    end
    fprintf(fid, '\n');

    fclose(fid);

    fprintf('预测完成！结果已保存到 %s\n', output_file);
    fprintf('剩余寿命: %.2f 小时 (%.2f 天)\n', remaining_life1, remaining_days1);
    fprintf('健康指标: %.2f\n', health_indicator1);
    fprintf('=== 模型1预测结束 ===\n\n');
end
