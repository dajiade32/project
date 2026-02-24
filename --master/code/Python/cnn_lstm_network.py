"""
双通道CNN-LSTM网络模块 (优化版)
实现融合通道-空间注意力和时间注意力机制的深度神经网络架构
针对CMAPSS FD001数据集的RUL预测任务进行优化
"""

import torch
import torch.nn as nn
import torch.nn.functional as F
import numpy as np
import matplotlib.pyplot as plt
from torch.optim.lr_scheduler import ReduceLROnPlateau
from torch.cuda.amp import autocast, GradScaler
from torch.utils.checkpoint import checkpoint
import math
import time
import warnings

class ChannelSpatialAttention(nn.Module):
    """
    通道-空间注意力机制 (优化版)
    用于CNN分支强化局部故障模式捕捉能力
    """

    def __init__(self, in_channels, reduction_ratio=16):
        """
        初始化通道-空间注意力

        Args:
            in_channels (int): 输入通道数
            reduction_ratio (int): 通道注意力的降维比例
        """
        super(ChannelSpatialAttention, self).__init__()

        # 改进的通道注意力模块 - 添加最大池化分支
        self.avg_pool = nn.AdaptiveAvgPool1d(1)
        self.max_pool = nn.AdaptiveMaxPool1d(1)

        # 共享的MLP层
        self.mlp = nn.Sequential(
            nn.Conv1d(in_channels, in_channels // reduction_ratio, 1, bias=False),
            nn.ReLU(inplace=True),
            nn.Conv1d(in_channels // reduction_ratio, in_channels, 1, bias=False)
        )

        # 改进的空间注意力模块
        self.spatial_attention = nn.Sequential(
            nn.Conv1d(2, 1, kernel_size=7, padding=3, bias=False),
            nn.BatchNorm1d(1),  # 添加BN层提升稳定性
            nn.Sigmoid()
        )

    def forward(self, x):
        """
        前向传播

        Args:
            x (torch.Tensor): 输入张量 (batch_size, channels, length)

        Returns:
            torch.Tensor: 注意力加权后的特征
        """
        # 改进的通道注意力 - 融合平均池化和最大池化
        avg_out = self.mlp(self.avg_pool(x))
        max_out = self.mlp(self.max_pool(x))
        channel_weights = torch.sigmoid(avg_out + max_out)
        x_channel = x * channel_weights

        # 空间注意力
        avg_pool = torch.mean(x_channel, dim=1, keepdim=True)
        max_pool, _ = torch.max(x_channel, dim=1, keepdim=True)
        spatial_input = torch.cat([avg_pool, max_pool], dim=1)
        spatial_weights = self.spatial_attention(spatial_input)
        x_spatial = x_channel * spatial_weights

        return x_spatial


class TemporalAttention(nn.Module):
    """
    时间注意力机制 (优化版)
    用于LSTM分支建模长程依赖关系
    """

    def __init__(self, hidden_dim, num_heads=8):
        """
        初始化时间注意力

        Args:
            hidden_dim (int): 隐藏层维度
            num_heads (int): 多头注意力的头数
        """
        super(TemporalAttention, self).__init__()
        self.hidden_dim = hidden_dim
        self.num_heads = num_heads
        self.head_dim = hidden_dim // num_heads

        assert hidden_dim % num_heads == 0, "hidden_dim必须能被num_heads整除"

        self.query_linear = nn.Linear(hidden_dim, hidden_dim)
        self.key_linear = nn.Linear(hidden_dim, hidden_dim)
        self.value_linear = nn.Linear(hidden_dim, hidden_dim)
        self.output_linear = nn.Linear(hidden_dim, hidden_dim)

        # 优化dropout比例
        self.dropout = nn.Dropout(0.15)
        self.layer_norm = nn.LayerNorm(hidden_dim)

        # 添加位置编码增强时间建模能力
        self.position_encoding = self._get_position_encoding(1000, hidden_dim)

    def _get_position_encoding(self, max_len, d_model):
        """生成位置编码"""
        pe = torch.zeros(max_len, d_model)
        position = torch.arange(0, max_len, dtype=torch.float).unsqueeze(1)
        div_term = torch.exp(torch.arange(0, d_model, 2).float() * (-math.log(10000.0) / d_model))
        pe[:, 0::2] = torch.sin(position * div_term)
        pe[:, 1::2] = torch.cos(position * div_term)
        return pe.unsqueeze(0)

    def forward(self, x):
        """
        前向传播

        Args:
            x (torch.Tensor): 输入张量 (batch_size, seq_len, hidden_dim)

        Returns:
            torch.Tensor: 注意力加权后的特征
        """
        batch_size, seq_len, _ = x.shape

        # 添加位置编码
        if self.position_encoding.device != x.device:
            self.position_encoding = self.position_encoding.to(x.device)
        x = x + self.position_encoding[:, :seq_len, :]

        # 计算查询、键、值
        Q = self.query_linear(x)
        K = self.key_linear(x)
        V = self.value_linear(x)

        # 重塑为多头形式
        Q = Q.view(batch_size, seq_len, self.num_heads, self.head_dim).transpose(1, 2)
        K = K.view(batch_size, seq_len, self.num_heads, self.head_dim).transpose(1, 2)
        V = V.view(batch_size, seq_len, self.num_heads, self.head_dim).transpose(1, 2)

        # 计算注意力分数
        attention_scores = torch.matmul(Q, K.transpose(-2, -1)) / math.sqrt(self.head_dim)
        attention_weights = F.softmax(attention_scores, dim=-1)
        attention_weights = self.dropout(attention_weights)

        # 应用注意力权重
        attended_values = torch.matmul(attention_weights, V)

        # 合并多头
        attended_values = attended_values.transpose(1, 2).contiguous().view(
            batch_size, seq_len, self.hidden_dim
        )

        # 输出投影
        output = self.output_linear(attended_values)

        # 残差连接和层归一化
        output = self.layer_norm(x + output)

        return output


class CNNBranch(nn.Module):
    """
    CNN分支网络 (优化版)
    用于提取局部故障模式特征
    """

    def __init__(self, input_dim, num_filters=[64, 128, 256], kernel_sizes=[3, 5, 7]):
        """
        初始化CNN分支

        Args:
            input_dim (int): 输入特征维度
            num_filters (list): 每层的滤波器数量
            kernel_sizes (list): 卷积核大小列表
        """
        super(CNNBranch, self).__init__()

        self.conv_layers = nn.ModuleList()
        self.attention_layers = nn.ModuleList()
        self.batch_norms = nn.ModuleList()

        in_channels = input_dim
        for i, (num_filter, kernel_size) in enumerate(zip(num_filters, kernel_sizes)):
            # 深度可分离卷积 - 提升效率
            conv_layer = nn.Sequential(
                # 深度卷积
                nn.Conv1d(in_channels, in_channels, kernel_size=kernel_size,
                         padding=kernel_size//2, groups=in_channels, bias=False),
                # 点卷积
                nn.Conv1d(in_channels, num_filter, kernel_size=1, bias=False)
            )
            self.conv_layers.append(conv_layer)

            # 批归一化
            self.batch_norms.append(nn.BatchNorm1d(num_filter))

            # 通道-空间注意力
            self.attention_layers.append(ChannelSpatialAttention(num_filter))

            in_channels = num_filter

        # 调整dropout比例
        self.dropout = nn.Dropout(0.25)

        # 改进的池化策略 - 结合平均池化和最大池化
        self.avg_pool = nn.AdaptiveAvgPool1d(1)
        self.max_pool = nn.AdaptiveMaxPool1d(1)

        # 输出维度
        self.output_dim = num_filters[-1] * 2  # 因为融合了两种池化

    def forward(self, x):
        """
        前向传播

        Args:
            x (torch.Tensor): 输入张量 (batch_size, seq_len, input_dim)

        Returns:
            torch.Tensor: CNN特征 (batch_size, output_dim)
        """
        # 转换维度: (batch_size, seq_len, input_dim) -> (batch_size, input_dim, seq_len)
        x = x.transpose(1, 2)

        for conv, bn, attention in zip(self.conv_layers, self.batch_norms, self.attention_layers):
            x = conv(x)
            x = bn(x)
            x = F.relu(x)
            x = attention(x)
            x = self.dropout(x)

        # 融合不同池化策略
        avg_pool = self.avg_pool(x).squeeze(-1)  # (batch_size, num_filters[-1])
        max_pool = self.max_pool(x).squeeze(-1)  # (batch_size, num_filters[-1])
        x = torch.cat([avg_pool, max_pool], dim=1)  # (batch_size, output_dim)

        return x


class LSTMBranch(nn.Module):
    """
    LSTM分支网络 (优化版)
    用于建模长程时间依赖关系
    """

    def __init__(self, input_dim, hidden_dim=128, num_layers=2, bidirectional=True):
        """
        初始化LSTM分支

        Args:
            input_dim (int): 输入特征维度
            hidden_dim (int): LSTM隐藏层维度
            num_layers (int): LSTM层数
            bidirectional (bool): 是否使用双向LSTM
        """
        super(LSTMBranch, self).__init__()

        self.hidden_dim = hidden_dim
        self.num_layers = num_layers
        self.bidirectional = bidirectional

        # 输入预处理层 - 提升LSTM输入质量
        self.input_projection = nn.Linear(input_dim, hidden_dim)
        self.input_norm = nn.LayerNorm(hidden_dim)

        # LSTM层
        self.lstm = nn.LSTM(
            hidden_dim, hidden_dim, num_layers,
            batch_first=True, dropout=0.25 if num_layers > 1 else 0,
            bidirectional=bidirectional
        )

        # 时间注意力
        lstm_output_dim = hidden_dim * 2 if bidirectional else hidden_dim
        self.temporal_attention = TemporalAttention(lstm_output_dim)

        # 输出层优化
        self.output_projection = nn.Sequential(
            nn.Linear(lstm_output_dim, lstm_output_dim),
            nn.ReLU(),
            nn.Dropout(0.2)
        )

        # 输出维度
        self.output_dim = lstm_output_dim

    def forward(self, x):
        """
        前向传播

        Args:
            x (torch.Tensor): 输入张量 (batch_size, seq_len, input_dim)

        Returns:
            torch.Tensor: LSTM特征 (batch_size, output_dim)
        """
        # 输入预处理
        x = self.input_projection(x)
        x = self.input_norm(x)

        # LSTM前向传播
        lstm_out, (h_n, c_n) = self.lstm(x)

        # 应用时间注意力
        attended_out = self.temporal_attention(lstm_out)

        # 取最后一个时间步的输出
        final_output = attended_out[:, -1, :]  # (batch_size, output_dim)

        # 输出投影
        final_output = self.output_projection(final_output)

        return final_output


class DualChannelCNNLSTM(nn.Module):
    """
    双通道CNN-LSTM网络 (优化版)
    融合CNN和LSTM分支进行RUL预测
    """

    def __init__(self, input_dim, cnn_filters=[64, 128, 256], cnn_kernels=[3, 5, 7],
                 lstm_hidden=128, lstm_layers=2, fusion_dim=256):
        """
        初始化双通道网络

        Args:
            input_dim (int): 输入特征维度
            cnn_filters (list): CNN滤波器数量列表
            cnn_kernels (list): CNN卷积核大小列表
            lstm_hidden (int): LSTM隐藏层维度
            lstm_layers (int): LSTM层数
            fusion_dim (int): 特征融合层维度
        """
        super(DualChannelCNNLSTM, self).__init__()

        # CNN分支
        self.cnn_branch = CNNBranch(input_dim, cnn_filters, cnn_kernels)

        # LSTM分支
        self.lstm_branch = LSTMBranch(input_dim, lstm_hidden, lstm_layers)

        # 改进的特征融合层
        total_feature_dim = self.cnn_branch.output_dim + self.lstm_branch.output_dim

        # 添加特征重要性权重
        self.feature_gate = nn.Sequential(
            nn.Linear(total_feature_dim, total_feature_dim // 4),
            nn.ReLU(),
            nn.Linear(total_feature_dim // 4, total_feature_dim),
            nn.Sigmoid()
        )

        # 优化的融合层
        self.fusion_layers = nn.Sequential(
            nn.Linear(total_feature_dim, fusion_dim),
            nn.BatchNorm1d(fusion_dim),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(fusion_dim, fusion_dim // 2),
            nn.BatchNorm1d(fusion_dim // 2),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(fusion_dim // 2, fusion_dim // 4),
            nn.ReLU(),
            nn.Dropout(0.1),
            nn.Linear(fusion_dim // 4, 1)
        )

        # 初始化权重
        self._initialize_weights()

    def _initialize_weights(self):
        """改进的权重初始化"""
        for m in self.modules():
            if isinstance(m, nn.Conv1d):
                nn.init.kaiming_normal_(m.weight, mode='fan_out', nonlinearity='relu')
            elif isinstance(m, nn.Linear):
                nn.init.xavier_normal_(m.weight)
                if m.bias is not None:
                    nn.init.constant_(m.bias, 0)
            elif isinstance(m, (nn.BatchNorm1d, nn.LayerNorm)):
                nn.init.constant_(m.weight, 1)
                nn.init.constant_(m.bias, 0)
            elif isinstance(m, nn.LSTM):
                for name, param in m.named_parameters():
                    if 'weight' in name:
                        nn.init.orthogonal_(param)
                    elif 'bias' in name:
                        nn.init.constant_(param, 0)

    def forward(self, x):
        """
        前向传播

        Args:
            x (torch.Tensor): 输入张量 (batch_size, seq_len, input_dim)

        Returns:
            torch.Tensor: RUL预测值 (batch_size, 1)
        """
        # CNN分支特征提取
        cnn_features = self.cnn_branch(x)

        # LSTM分支特征提取
        lstm_features = self.lstm_branch(x)

        # 特征融合
        fused_features = torch.cat([cnn_features, lstm_features], dim=1)

        # 应用特征门控
        feature_weights = self.feature_gate(fused_features)
        gated_features = fused_features * feature_weights

        # RUL预测
        rul_prediction = self.fusion_layers(gated_features)

        return rul_prediction

    def get_feature_representations(self, x):
        """
        获取中间特征表示

        Args:
            x (torch.Tensor): 输入张量

        Returns:
            dict: 包含各层特征的字典
        """
        with torch.no_grad():
            cnn_features = self.cnn_branch(x)
            lstm_features = self.lstm_branch(x)
            fused_features = torch.cat([cnn_features, lstm_features], dim=1)
            feature_weights = self.feature_gate(fused_features)
            gated_features = fused_features * feature_weights

            return {
                'cnn_features': cnn_features,
                'lstm_features': lstm_features,
                'fused_features': fused_features,
                'feature_weights': feature_weights,
                'gated_features': gated_features
            }


class OptimizedDualChannelCNNLSTM(nn.Module):
    """
    优化的双通道CNN-LSTM网络
    集成混合精度训练、梯度累积和内存优化等技术
    """

    def __init__(self, input_dim, cnn_filters=[64, 128, 256], cnn_kernels=[3, 5, 7],
                 lstm_hidden=128, lstm_layers=2, fusion_dim=256,
                 enable_checkpointing=True, enable_mixed_precision=True):
        """
        初始化优化的双通道网络

        Args:
            input_dim (int): 输入特征维度
            cnn_filters (list): CNN滤波器数量列表
            cnn_kernels (list): CNN卷积核大小列表
            lstm_hidden (int): LSTM隐藏层维度
            lstm_layers (int): LSTM层数
            fusion_dim (int): 特征融合层维度
            enable_checkpointing (bool): 是否启用梯度检查点
            enable_mixed_precision (bool): 是否启用混合精度训练
        """
        super(OptimizedDualChannelCNNLSTM, self).__init__()

        self.enable_checkpointing = enable_checkpointing
        self.enable_mixed_precision = enable_mixed_precision

        # 优化的CNN分支（减少参数量）
        self.cnn_branch = self._create_efficient_cnn_branch(input_dim, cnn_filters, cnn_kernels)

        # 优化的LSTM分支
        self.lstm_branch = self._create_efficient_lstm_branch(input_dim, lstm_hidden, lstm_layers)

        # 简化的特征融合层
        total_feature_dim = self.cnn_branch.output_dim + self.lstm_branch.output_dim

        # 更高效的融合策略
        self.fusion_layers = nn.Sequential(
            nn.Linear(total_feature_dim, fusion_dim),
            nn.BatchNorm1d(fusion_dim),
            nn.ReLU(inplace=True),
            nn.Dropout(0.2),
            nn.Linear(fusion_dim, fusion_dim // 4),
            nn.ReLU(inplace=True),
            nn.Dropout(0.1),
            nn.Linear(fusion_dim // 4, 1)
        )

        # 权重初始化
        self._initialize_weights()

    def _create_efficient_cnn_branch(self, input_dim, num_filters, kernel_sizes):
        """创建高效的CNN分支"""
        return CNNBranch(input_dim, num_filters, kernel_sizes)

    def _create_efficient_lstm_branch(self, input_dim, hidden_dim, num_layers):
        """创建高效的LSTM分支"""
        return LSTMBranch(input_dim, hidden_dim, num_layers)

    def _initialize_weights(self):
        """优化的权重初始化"""
        for m in self.modules():
            if isinstance(m, nn.Conv1d):
                nn.init.kaiming_normal_(m.weight, mode='fan_out', nonlinearity='relu')
            elif isinstance(m, nn.Linear):
                nn.init.xavier_normal_(m.weight)
                if m.bias is not None:
                    nn.init.constant_(m.bias, 0)
            elif isinstance(m, (nn.BatchNorm1d, nn.LayerNorm)):
                nn.init.constant_(m.weight, 1)
                nn.init.constant_(m.bias, 0)

    def forward(self, x):
        """
        优化的前向传播

        Args:
            x (torch.Tensor): 输入张量 (batch_size, seq_len, input_dim)

        Returns:
            torch.Tensor: RUL预测值 (batch_size, 1)
        """
        if self.enable_checkpointing and self.training:
            # 使用梯度检查点节省内存
            cnn_features = checkpoint(self.cnn_branch, x)
            lstm_features = checkpoint(self.lstm_branch, x)
        else:
            # 标准前向传播
            cnn_features = self.cnn_branch(x)
            lstm_features = self.lstm_branch(x)

        # 特征融合
        fused_features = torch.cat([cnn_features, lstm_features], dim=1)

        # RUL预测
        rul_prediction = self.fusion_layers(fused_features)

        return rul_prediction

    def get_model_size(self):
        """获取模型大小信息"""
        param_count = sum(p.numel() for p in self.parameters())
        trainable_params = sum(p.numel() for p in self.parameters() if p.requires_grad)

        return {
            'total_parameters': param_count,
            'trainable_parameters': trainable_params,
            'model_size_mb': param_count * 4 / (1024 * 1024)  # 假设float32
        }


class OptimizedRULTrainer:
    """
    优化的RUL预测模型训练器
    集成混合精度训练、梯度累积、自适应学习率等优化技术
    """

    def __init__(self, model, device='cpu', enable_mixed_precision=True,
                 gradient_accumulation_steps=1, max_grad_norm=1.0):
        """
        初始化优化训练器

        Args:
            model: 模型实例
            device (str): 计算设备
            enable_mixed_precision (bool): 是否启用混合精度训练
            gradient_accumulation_steps (int): 梯度累积步数
            max_grad_norm (float): 梯度裁剪阈值
        """
        self.model = model.to(device)
        self.device = device
        self.enable_mixed_precision = enable_mixed_precision and device != 'cpu'
        self.gradient_accumulation_steps = gradient_accumulation_steps
        self.max_grad_norm = max_grad_norm

        # 混合精度训练
        if self.enable_mixed_precision:
            self.scaler = GradScaler()

        # 训练历史
        self.training_history = {
            'train_loss': [],
            'val_loss': [],
            'train_mae': [],
            'val_mae': [],
            'learning_rates': [],
            'epoch_times': []
        }

        # 性能统计
        self.performance_stats = {
            'total_training_time': 0,
            'average_epoch_time': 0,
            'best_val_loss': float('inf'),
            'best_epoch': 0
        }

    def compute_aic(self, mse_loss, num_params, num_samples, U, M, L):
        """
        计算AIC准则

        Args:
            mse_loss (float): 均方误差
            num_params (int): 模型参数数量
            num_samples (int): 样本数量
            U (int): 传感器通道数
            M (int): 个性化数据集大小
            L (int): 时间窗口长度

        Returns:
            float: AIC值
        """
        aic = 2 * num_params + U * M * L * (np.log(2 * np.pi * mse_loss) + 1)
        return aic

    def train_epoch_optimized(self, dataloader, optimizer, criterion):
        """
        优化的训练一个epoch（支持混合精度和梯度累积）

        Args:
            dataloader: 数据加载器
            optimizer: 优化器
            criterion: 损失函数

        Returns:
            tuple: (平均损失, 平均MAE)
        """
        self.model.train()
        total_loss = 0
        total_mae = 0
        num_batches = 0

        # 梯度累积计数器
        accumulation_counter = 0

        for batch_idx, (batch_data, batch_labels) in enumerate(dataloader):
            batch_data = batch_data.to(self.device, non_blocking=True)
            batch_labels = batch_labels.to(self.device, non_blocking=True)

            # 混合精度前向传播
            if self.enable_mixed_precision:
                with autocast():
                    predictions = self.model(batch_data)
                    loss = criterion(predictions, batch_labels)
                    # 梯度累积
                    loss = loss / self.gradient_accumulation_steps

                # 混合精度反向传播
                self.scaler.scale(loss).backward()

                accumulation_counter += 1

                # 梯度累积步骤完成时更新参数
                if accumulation_counter % self.gradient_accumulation_steps == 0:
                    # 梯度裁剪
                    self.scaler.unscale_(optimizer)
                    torch.nn.utils.clip_grad_norm_(self.model.parameters(), self.max_grad_norm)

                    # 优化器步骤
                    self.scaler.step(optimizer)
                    self.scaler.update()
                    optimizer.zero_grad()
            else:
                # 标准精度训练
                predictions = self.model(batch_data)
                loss = criterion(predictions, batch_labels)
                loss = loss / self.gradient_accumulation_steps

                loss.backward()

                accumulation_counter += 1

                if accumulation_counter % self.gradient_accumulation_steps == 0:
                    torch.nn.utils.clip_grad_norm_(self.model.parameters(), self.max_grad_norm)
                    optimizer.step()
                    optimizer.zero_grad()

            # 计算指标（使用原始loss，不是累积后的）
            with torch.no_grad():
                original_loss = criterion(predictions, batch_labels)
                total_loss += original_loss.item()
                mae = torch.mean(torch.abs(predictions - batch_labels))
                total_mae += mae.item()
                num_batches += 1

        # 处理最后不完整的累积步骤
        if accumulation_counter % self.gradient_accumulation_steps != 0:
            if self.enable_mixed_precision:
                self.scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(self.model.parameters(), self.max_grad_norm)
                self.scaler.step(optimizer)
                self.scaler.update()
            else:
                torch.nn.utils.clip_grad_norm_(self.model.parameters(), self.max_grad_norm)
                optimizer.step()
            optimizer.zero_grad()

        avg_loss = total_loss / num_batches
        avg_mae = total_mae / num_batches

        return avg_loss, avg_mae

    def validate_epoch(self, dataloader, criterion):
        """
        验证一个epoch

        Args:
            dataloader: 验证数据加载器
            criterion: 损失函数

        Returns:
            tuple: (平均损失, 平均MAE)
        """
        self.model.eval()
        total_loss = 0
        total_mae = 0
        num_batches = 0

        with torch.no_grad():
            for batch_data, batch_labels in dataloader:
                batch_data = batch_data.to(self.device)
                batch_labels = batch_labels.to(self.device)

                predictions = self.model(batch_data)
                loss = criterion(predictions, batch_labels)

                total_loss += loss.item()
                mae = torch.mean(torch.abs(predictions - batch_labels))
                total_mae += mae.item()
                num_batches += 1

        avg_loss = total_loss / num_batches
        avg_mae = total_mae / num_batches

        return avg_loss, avg_mae

    def train_optimized(self, train_dataloader, val_dataloader=None, epochs=100,
                       learning_rate=0.001, weight_decay=1e-5, warmup_epochs=5,
                       use_cosine_annealing=True, save_checkpoints=True):
        """
        优化的模型训练方法

        Args:
            train_dataloader: 训练数据加载器
            val_dataloader: 验证数据加载器
            epochs (int): 训练轮数
            learning_rate (float): 初始学习率
            weight_decay (float): 权重衰减
            warmup_epochs (int): 学习率预热轮数
            use_cosine_annealing (bool): 是否使用余弦退火
            save_checkpoints (bool): 是否保存检查点

        Returns:
            dict: 训练历史和性能统计
        """
        print("开始优化训练双通道CNN-LSTM模型...")
        print(f"混合精度训练: {'启用' if self.enable_mixed_precision else '禁用'}")
        print(f"梯度累积步数: {self.gradient_accumulation_steps}")
        print(f"设备: {self.device}")

        start_time = time.time()

        # 优化的优化器
        optimizer = torch.optim.AdamW(
            self.model.parameters(),
            lr=learning_rate,
            weight_decay=weight_decay,
            betas=(0.9, 0.999),
            eps=1e-8
        )

        # 改进的损失函数
        criterion = nn.SmoothL1Loss(beta=1.0)

        # 学习率调度器
        if use_cosine_annealing:
            scheduler = torch.optim.lr_scheduler.CosineAnnealingWarmRestarts(
                optimizer, T_0=max(10, epochs // 10), T_mult=2, eta_min=learning_rate * 0.01
            )
        else:
            scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
                optimizer, mode='min', factor=0.5, patience=10, verbose=True
            )

        # 学习率预热
        warmup_scheduler = None
        if warmup_epochs > 0:
            warmup_scheduler = torch.optim.lr_scheduler.LinearLR(
                optimizer, start_factor=0.1, total_iters=warmup_epochs
            )

        best_val_loss = float('inf')
        patience_counter = 0
        patience = 20

        for epoch in range(epochs):
            epoch_start_time = time.time()

            # 学习率预热
            if warmup_scheduler is not None and epoch < warmup_epochs:
                current_lr = warmup_scheduler.get_last_lr()[0]
            else:
                current_lr = optimizer.param_groups[0]['lr']

            # 训练
            train_loss, train_mae = self.train_epoch_optimized(train_dataloader, optimizer, criterion)

            # 记录训练历史
            self.training_history['train_loss'].append(train_loss)
            self.training_history['train_mae'].append(train_mae)
            self.training_history['learning_rates'].append(current_lr)

            epoch_time = time.time() - epoch_start_time
            self.training_history['epoch_times'].append(epoch_time)

            # 验证
            if val_dataloader is not None:
                val_loss, val_mae = self.validate_epoch(val_dataloader, criterion)
                self.training_history['val_loss'].append(val_loss)
                self.training_history['val_mae'].append(val_mae)

                # 学习率调度
                if warmup_scheduler is not None and epoch < warmup_epochs:
                    warmup_scheduler.step()
                elif use_cosine_annealing:
                    scheduler.step()
                else:
                    scheduler.step(val_loss)

                # 早停和模型保存
                if val_loss < best_val_loss:
                    best_val_loss = val_loss
                    patience_counter = 0
                    self.performance_stats['best_val_loss'] = best_val_loss
                    self.performance_stats['best_epoch'] = epoch

                    if save_checkpoints:
                        torch.save({
                            'epoch': epoch,
                            'model_state_dict': self.model.state_dict(),
                            'optimizer_state_dict': optimizer.state_dict(),
                            'val_loss': val_loss,
                            'training_history': self.training_history
                        }, 'best_model_checkpoint.pth')
                else:
                    patience_counter += 1

                if patience_counter >= patience:
                    print(f"早停于第 {epoch+1} 轮，最佳验证损失: {best_val_loss:.6f}")
                    break

                # 进度报告
                if epoch % 5 == 0 or epoch < 10:
                    print(f"Epoch {epoch+1}/{epochs} | Time: {epoch_time:.2f}s")
                    print(f"Train Loss: {train_loss:.6f}, Train MAE: {train_mae:.4f}")
                    print(f"Val Loss: {val_loss:.6f}, Val MAE: {val_mae:.4f}")
                    print(f"Learning Rate: {current_lr:.8f}")
                    print("-" * 60)
            else:
                # 无验证集的情况
                if warmup_scheduler is not None and epoch < warmup_epochs:
                    warmup_scheduler.step()
                elif use_cosine_annealing:
                    scheduler.step()

                if epoch % 5 == 0 or epoch < 10:
                    print(f"Epoch {epoch+1}/{epochs} | Time: {epoch_time:.2f}s")
                    print(f"Train Loss: {train_loss:.6f}, Train MAE: {train_mae:.4f}")
                    print(f"Learning Rate: {current_lr:.8f}")
                    print("-" * 60)

        # 训练完成统计
        total_time = time.time() - start_time
        self.performance_stats['total_training_time'] = total_time
        self.performance_stats['average_epoch_time'] = np.mean(self.training_history['epoch_times'])

        print("=" * 60)
        print("训练完成!")
        print(f"总训练时间: {total_time:.2f}s")
        print(f"平均每轮时间: {self.performance_stats['average_epoch_time']:.2f}s")
        if val_dataloader is not None:
            print(f"最佳验证损失: {best_val_loss:.6f} (第 {self.performance_stats['best_epoch']+1} 轮)")
        print("=" * 60)

        return {
            'training_history': self.training_history,
            'performance_stats': self.performance_stats
        }

    def predict(self, dataloader):
        """
        模型预测

        Args:
            dataloader: 数据加载器

        Returns:
            tuple: (预测值, 真实值)
        """
        self.model.eval()
        predictions = []
        true_values = []

        with torch.no_grad():
            for batch_data, batch_labels in dataloader:
                batch_data = batch_data.to(self.device)
                batch_predictions = self.model(batch_data)

                predictions.extend(batch_predictions.cpu().numpy().flatten())
                true_values.extend(batch_labels.cpu().numpy().flatten())

        return np.array(predictions), np.array(true_values)


class RULTrainer(OptimizedRULTrainer):
    """
    原始RUL训练器（向后兼容性别名）
    继承自OptimizedRULTrainer，保持API兼容性
    """

    def __init__(self, model, device='cpu'):
        """
        初始化训练器（保持原有API）

        Args:
            model: 模型实例
            device (str): 计算设备
        """
        super().__init__(
            model=model,
            device=device,
            enable_mixed_precision=False,  # 默认禁用混合精度以保持兼容性
            gradient_accumulation_steps=1,
            max_grad_norm=1.0
        )

    def train_epoch(self, dataloader, optimizer, criterion):
        """保持原有API的训练方法"""
        return self.train_epoch_optimized(dataloader, optimizer, criterion)

    def train(self, train_dataloader, val_dataloader=None, epochs=100,
              learning_rate=0.001, weight_decay=1e-5):
        """保持原有API的训练方法"""
        result = self.train_optimized(
            train_dataloader, val_dataloader, epochs,
            learning_rate, weight_decay, warmup_epochs=0,
            use_cosine_annealing=True, save_checkpoints=True
        )
        return result['training_history']

    def visualize_training_history(self):
        """可视化训练历史"""
        fig, axes = plt.subplots(1, 2, figsize=(15, 5))

        # 损失曲线
        axes[0].plot(self.training_history['train_loss'], label='训练损失')
        if self.training_history['val_loss']:
            axes[0].plot(self.training_history['val_loss'], label='验证损失')
        axes[0].set_xlabel('Epoch')
        axes[0].set_ylabel('Loss')
        axes[0].set_title('训练损失曲线')
        axes[0].legend()
        axes[0].grid(True, alpha=0.3)

        # MAE曲线
        axes[1].plot(self.training_history['train_mae'], label='训练MAE')
        if self.training_history['val_mae']:
            axes[1].plot(self.training_history['val_mae'], label='验证MAE')
        axes[1].set_xlabel('Epoch')
        axes[1].set_ylabel('MAE')
        axes[1].set_title('平均绝对误差曲线')
        axes[1].legend()
        axes[1].grid(True, alpha=0.3)

        plt.tight_layout()
        plt.show()
