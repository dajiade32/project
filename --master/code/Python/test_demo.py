# test_demo.py - RUL预测算法演示脚本
# 生成模拟数据并展示算法效果

import os
import sys
import numpy as np
import json
from datetime import datetime

# 添加当前目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

print("=" * 70)
print("RUL预测算法演示 - 双通道CNN-LSTM + 注意力DTW + DDPG优化")
print("=" * 70)

# 导入核心模块
try:
    import torch
    from cnn_lstm_network import DualChannelCNNLSTM, RULTrainer
    from data_preprocessing import FARProcessor
    from attention_dtw import AttentionDTW, SimilarityBasedDatasetBuilder
    from ddpg_optimizer import DDPGAgent, RULEnvironment
    print("✓ 所有核心模块导入成功")
    TORCH_AVAILABLE = True
except ImportError as e:
    print(f"✗ 模块导入失败: {e}")
    TORCH_AVAILABLE = False
    exit(1)


def generate_simulated_data(n_samples=100, seq_length=50, n_features=15, 
                            degradation_type='linear'):
    """
    生成模拟的车轮退化数据
    
    Args:
        n_samples: 样本数量
        seq_length: 时间序列长度
        n_features: 特征数量（传感器数量）
        degradation_type: 退化类型 ('linear', 'exponential', 'random')
    
    Returns:
        data: (n_samples, seq_length, n_features) 数据数组
        rul_labels: (n_samples,) RUL标签
    """
    np.random.seed(42)
    
    data = np.zeros((n_samples, seq_length, n_features))
    rul_labels = np.zeros(n_samples)
    
    for i in range(n_samples):
        # 随机RUL值（剩余使用寿命，单位：小时）
        true_rul = np.random.uniform(50, 500)
        rul_labels[i] = true_rul
        
        # 计算退化进度（0-1之间，越大越接近失效）
        degradation_progress = 1 - (true_rul / 500)
        
        for j in range(n_features):
            # 基础信号
            t = np.linspace(0, 1, seq_length)
            
            # 不同传感器有不同的退化模式
            if degradation_type == 'linear':
                signal = t * degradation_progress * (j % 3 + 1) * 0.5
            elif degradation_type == 'exponential':
                signal = np.exp(t * degradation_progress * 0.5) - 1
            else:
                signal = t * degradation_progress * np.random.rand()
            
            # 添加噪声
            noise = np.random.randn(seq_length) * 0.05 * (1 + degradation_progress)
            signal = signal + noise
            
            # 添加周期性波动（模拟振动信号）
            if j in [0, 3, 6, 9, 12]:  # 振动传感器
                signal += 0.1 * np.sin(2 * np.pi * 5 * t) * (1 + degradation_progress * 2)
            
            data[i, :, j] = signal
    
    return data, rul_labels


def demo_data_preprocessing():
    """演示数据预处理模块"""
    print("\n" + "=" * 70)
    print("【1】数据预处理模块 (FARProcessor)")
    print("=" * 70)
    
    # 生成测试数据
    test_data = np.random.randn(100, 15) * 0.1 + np.linspace(0, 1, 100).reshape(-1, 1)
    
    try:
        processor = FARProcessor(
            lowess_frac=0.3,
            spline_smoothing=0.1,
            enable_feature_selection=True,
            max_features=15
        )
        
        print(f"输入数据形状: {test_data.shape}")
        
        # 处理单个序列
        processed = processor.process_single_sequence(test_data)
        print(f"处理后数据形状: {processed.shape}")
        print("✓ 数据预处理成功")
        
        return processor
    except Exception as e:
        print(f"✗ 数据预处理失败: {e}")
        return None


def demo_attention_dtw():
    """演示注意力DTW模块"""
    print("\n" + "=" * 70)
    print("【2】注意力DTW模块 (AttentionDTW)")
    print("=" * 70)
    
    try:
        # 创建两个测试序列
        seq1 = np.random.randn(50, 15)
        seq2 = np.random.randn(50, 15) + 0.5  # 添加偏移
        
        dtw = AttentionDTW(
            input_dim=15,
            device='cpu',
            use_fast_dtw=True,
            enable_caching=True
        )
        
        print(f"序列1形状: {seq1.shape}")
        print(f"序列2形状: {seq2.shape}")
        
        # 计算相似度
        similarity = dtw.compute_similarity(seq1, seq2)
        print(f"DTW相似度: {similarity:.4f}")
        
        # 获取缓存统计
        cache_stats = dtw.get_cache_stats()
        print(f"缓存状态: {cache_stats}")
        
        print("✓ 注意力DTW模块测试成功")
        return dtw
    except Exception as e:
        print(f"✗ 注意力DTW测试失败: {e}")
        import traceback
        traceback.print_exc()
        return None


def demo_cnn_lstm_model():
    """演示CNN-LSTM模型"""
    print("\n" + "=" * 70)
    print("【3】双通道CNN-LSTM模型")
    print("=" * 70)
    
    try:
        # 创建模型
        model = DualChannelCNNLSTM(
            input_dim=15,
            cnn_filters=[64, 128, 256],
            cnn_kernels=[3, 5, 7],
            lstm_hidden=128,
            lstm_layers=2,
            fusion_dim=256
        )
        
        print(f"模型参数量: {sum(p.numel() for p in model.parameters()):,}")
        print(f"模型结构:")
        print(model)
        
        # 测试前向传播
        test_input = torch.randn(4, 50, 15)  # batch=4, seq=50, features=15
        output = model(test_input)
        
        print(f"\n测试输入形状: {test_input.shape}")
        print(f"输出形状: {output.shape}")
        print("✓ CNN-LSTM模型测试成功")
        
        return model
    except Exception as e:
        print(f"✗ CNN-LSTM模型测试失败: {e}")
        return None


def demo_ddpg_optimizer():
    """演示DDPG优化器"""
    print("\n" + "=" * 70)
    print("【4】DDPG强化学习优化器")
    print("=" * 70)
    
    try:
        # 创建环境
        env = RULEnvironment(min_L=30, max_L=100, min_M=50, max_M=200)
        
        # 获取初始状态，确定实际维度
        initial_state = env.get_state(mse_loss=0.1, aic_value=100, dtw_similarity=0.8)
        actual_state_dim = len(initial_state)
        
        # 创建智能体（使用实际状态维度）
        agent = DDPGAgent(
            state_dim=actual_state_dim,  # 使用实际状态维度
            action_dim=2,  # 动作维度（L和M调整）
            device='cpu',
            lr_actor=1e-4,
            lr_critic=1e-3
        )
        
        print(f"环境配置: L范围=[{env.min_L}, {env.max_L}], M范围=[{env.min_M}, {env.max_M}]")
        print(f"智能体配置: state_dim={actual_state_dim}, action_dim=2")
        print(f"初始状态: {initial_state}")
        
        # 测试动作选择
        action = agent.select_action(initial_state)
        print(f"选择的动作(调整L和M): {action}")
        
        # 执行一步环境交互
        result = env.step(action)
        if len(result) == 4:
            next_state, reward, done, info = result
        else:
            next_state, reward, done = result
            info = {}
        print(f"奖励: {reward:.4f}, 是否结束: {done}")
        
        print("✓ DDPG优化器测试成功")
        return agent
    except Exception as e:
        print(f"✗ DDPG优化器测试失败: {e}")
        import traceback
        traceback.print_exc()
        return None


def demo_full_prediction():
    """演示完整预测流程"""
    print("\n" + "=" * 70)
    print("【5】完整预测流程演示")
    print("=" * 70)
    
    try:
        # 生成测试数据
        print("生成模拟传感器数据...")
        test_data, true_rul = generate_simulated_data(n_samples=10, seq_length=50)
        print(f"生成数据形状: {test_data.shape}")
        print(f"真实RUL范围: {true_rul.min():.1f} - {true_rul.max():.1f} 小时")
        
        # 直接创建模型进行预测（不加载预训练模型）
        print("\n初始化CNN-LSTM模型（使用随机权重演示）...")
        model = DualChannelCNNLSTM(
            input_dim=15,
            cnn_filters=[64, 128, 256],
            cnn_kernels=[3, 5, 7],
            lstm_hidden=128,
            lstm_layers=2,
            fusion_dim=256
        )
        model.eval()
        
        # 初始化FAR处理器
        far_processor = FARProcessor(
            lowess_frac=0.3,
            spline_smoothing=0.1,
            enable_feature_selection=True,
            max_features=15
        )
        
        # 执行预测
        print("执行RUL预测...")
        predictions = []
        with torch.no_grad():
            for i in range(min(5, len(test_data))):
                # 预处理数据
                try:
                    processed_data = far_processor.process_single_sequence(test_data[i])
                except:
                    processed_data = test_data[i]
                
                # 确保维度正确
                if processed_data.ndim == 1:
                    processed_data = processed_data.reshape(-1, 1)
                if processed_data.shape[1] < 15:
                    padding = np.zeros((processed_data.shape[0], 15 - processed_data.shape[1]))
                    processed_data = np.hstack([processed_data, padding])
                elif processed_data.shape[1] > 15:
                    processed_data = processed_data[:, :15]
                
                # 预测
                input_tensor = torch.FloatTensor(processed_data).unsqueeze(0)
                pred_rul = model(input_tensor).numpy().flatten()[0]
                
                # 确保预测值为正
                pred_rul = max(0, pred_rul)
                
                # 计算健康指标
                total_life = true_rul[i] + pred_rul
                health = min(100, max(0, (pred_rul / max(total_life, 1)) * 100))
                
                predictions.append({
                    'true_rul': true_rul[i],
                    'predicted_rul': pred_rul,
                    'health_indicator': health
                })
        
        # 显示结果
        print("\n预测结果:")
        print("-" * 70)
        print(f"{'样本':^6} | {'真实RUL':^12} | {'预测RUL':^12} | {'误差':^10} | {'健康度':^8}")
        print("-" * 70)
        
        for i, pred in enumerate(predictions):
            error = abs(pred['predicted_rul'] - pred['true_rul'])
            print(f"{i+1:^6} | {pred['true_rul']:^12.1f} | {pred['predicted_rul']:^12.1f} | {error:^10.1f} | {pred['health_indicator']:^8.1f}")
        
        print("-" * 70)
        print("\n注意: 此演示使用随机初始化权重，预测结果不具实际意义。")
        print("      实际应用中需要使用训练好的模型权重。")
        print("✓ 完整预测流程测试成功")
        
        return predictions
    except Exception as e:
        print(f"✗ 完整预测流程测试失败: {e}")
        import traceback
        traceback.print_exc()
        return None


def demo_training_simulation():
    """演示模型训练过程（简短版）"""
    print("\n" + "=" * 70)
    print("【6】模型训练演示（快速版）")
    print("=" * 70)
    
    try:
        # 生成训练数据
        print("生成训练数据...")
        train_data, train_labels = generate_simulated_data(n_samples=50, seq_length=30)
        
        # 转换为张量
        train_tensor = torch.FloatTensor(train_data)
        label_tensor = torch.FloatTensor(train_labels)
        
        # 创建模型
        model = DualChannelCNNLSTM(
            input_dim=15,
            cnn_filters=[32, 64],  # 简化模型用于演示
            cnn_kernels=[3, 5],
            lstm_hidden=64,
            lstm_layers=1,
            fusion_dim=128
        )
        
        # 简单训练
        optimizer = torch.optim.Adam(model.parameters(), lr=0.001)
        criterion = torch.nn.MSELoss()
        
        print("开始训练（5个epoch快速演示）...")
        for epoch in range(5):
            model.train()
            optimizer.zero_grad()
            output = model(train_tensor)
            loss = criterion(output.squeeze(), label_tensor)
            loss.backward()
            optimizer.step()
            print(f"Epoch {epoch+1}/5, Loss: {loss.item():.4f}")
        
        print("✓ 训练演示完成")
        return model
    except Exception as e:
        print(f"✗ 训练演示失败: {e}")
        return None


def save_demo_results(results):
    """保存演示结果"""
    output_file = 'demo_results.json'
    
    output = {
        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'description': 'RUL预测算法演示结果',
        'modules_tested': [
            'FARProcessor (数据预处理)',
            'AttentionDTW (注意力DTW)',
            'DualChannelCNNLSTM (双通道CNN-LSTM)',
            'DDPGAgent (强化学习优化器)',
            '完整预测流程',
            '训练演示'
        ],
        'predictions': results
    }
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    
    print(f"\n演示结果已保存到: {output_file}")


if __name__ == '__main__':
    print("\n开始模块测试...\n")
    
    # 1. 数据预处理
    processor = demo_data_preprocessing()
    
    # 2. 注意力DTW
    dtw = demo_attention_dtw()
    
    # 3. CNN-LSTM模型
    model = demo_cnn_lstm_model()
    
    # 4. DDPG优化器
    agent = demo_ddpg_optimizer()
    
    # 5. 完整预测流程
    predictions = demo_full_prediction()
    
    # 6. 训练演示
    trained_model = demo_training_simulation()
    
    # 保存结果
    if predictions:
        save_demo_results(predictions)
    
    print("\n" + "=" * 70)
    print("演示完成！")
    print("=" * 70)
