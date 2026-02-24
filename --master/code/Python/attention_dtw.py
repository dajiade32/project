"""
注意力机制优化的动态时间规整(DTW)模块
实现基于注意力机制的多维DTW算法，用于计算多传感器时间序列相似度
"""

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from scipy.spatial.distance import euclidean
import matplotlib.pyplot as plt
import seaborn as sns

# 尝试导入numba，如果失败则使用普通Python函数
try:
    from numba import jit
    NUMBA_AVAILABLE = True
except ImportError:
    print("警告: numba未安装，DTW计算将使用普通Python实现（速度较慢）")
    NUMBA_AVAILABLE = False
    # 定义一个空的装饰器
    def jit(nopython=True):
        def decorator(func):
            return func
        return decorator

class AttentionMechanism(nn.Module):
    """
    注意力机制模块
    用于动态学习各传感器通道的权重分布
    """
    
    def __init__(self, input_dim, hidden_dim=64, num_heads=4):
        """
        初始化注意力机制
        
        Args:
            input_dim (int): 输入特征维度（传感器数量）
            hidden_dim (int): 隐藏层维度
            num_heads (int): 多头注意力的头数
        """
        super(AttentionMechanism, self).__init__()
        self.input_dim = input_dim
        self.hidden_dim = hidden_dim
        self.num_heads = num_heads
        self.head_dim = hidden_dim // num_heads
        
        # 多头注意力层
        self.query_linear = nn.Linear(input_dim, hidden_dim)
        self.key_linear = nn.Linear(input_dim, hidden_dim)
        self.value_linear = nn.Linear(input_dim, hidden_dim)
        
        # 输出投影层
        self.output_linear = nn.Linear(hidden_dim, input_dim)
        
        # 层归一化
        self.layer_norm = nn.LayerNorm(input_dim)
        
        # Dropout
        self.dropout = nn.Dropout(0.1)
        
    def forward(self, x):
        """
        前向传播
        
        Args:
            x (torch.Tensor): 输入张量 (batch_size, seq_len, input_dim)
            
        Returns:
            tuple: (注意力权重, 加权特征)
        """
        batch_size, seq_len, _ = x.shape
        
        # 计算查询、键、值
        Q = self.query_linear(x)  # (batch_size, seq_len, hidden_dim)
        K = self.key_linear(x)   # (batch_size, seq_len, hidden_dim)
        V = self.value_linear(x)  # (batch_size, seq_len, hidden_dim)
        
        # 重塑为多头形式
        Q = Q.view(batch_size, seq_len, self.num_heads, self.head_dim).transpose(1, 2)
        K = K.view(batch_size, seq_len, self.num_heads, self.head_dim).transpose(1, 2)
        V = V.view(batch_size, seq_len, self.num_heads, self.head_dim).transpose(1, 2)
        
        # 计算注意力分数
        attention_scores = torch.matmul(Q, K.transpose(-2, -1)) / np.sqrt(self.head_dim)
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
        
        # 计算特征级别的注意力权重（用于DTW）
        # 我们需要计算每个特征维度的重要性，而不是序列位置的重要性
        # 使用输出的方差作为特征重要性的代理
        feature_importance = torch.var(output, dim=1)  # (batch_size, input_dim)
        feature_attention = F.softmax(feature_importance, dim=1)  # 归一化为概率分布

        return feature_attention, output


class AttentionDTW:
    """
    基于注意力机制的动态时间规整算法
    """
    
    def __init__(self, input_dim, device='cpu', use_fast_dtw=True, enable_caching=True):
        """
        初始化注意力DTW

        Args:
            input_dim (int): 输入特征维度
            device (str): 计算设备
            use_fast_dtw (bool): 是否使用快速DTW计算
            enable_caching (bool): 是否启用缓存机制
        """
        self.input_dim = input_dim
        self.device = device
        self.use_fast_dtw = use_fast_dtw
        self.enable_caching = enable_caching

        # 初始化注意力机制
        self.attention_model = AttentionMechanism(input_dim).to(device)

        # 优化器
        self.optimizer = torch.optim.Adam(self.attention_model.parameters(), lr=0.001)

        # 训练历史
        self.training_history = []

        # 缓存机制
        if self.enable_caching:
            self.similarity_cache = {}
            self.attention_cache = {}
            self.cache_hits = 0
            self.cache_misses = 0
        
    def _compute_distance_matrix(self, seq1, seq2, attention_weights):
        """
        计算加权距离矩阵（向量化优化版本）

        Args:
            seq1 (np.array): 第一个序列 (len1, features)
            seq2 (np.array): 第二个序列 (len2, features)
            attention_weights (np.array): 注意力权重 (features,)

        Returns:
            np.array: 距离矩阵 (len1, len2)
        """
        # 向量化计算距离矩阵
        # seq1: (len1, features), seq2: (len2, features)
        len1, len2 = len(seq1), len(seq2)

        # 预先应用注意力权重
        weighted_seq1 = seq1 * attention_weights  # (len1, features)
        weighted_seq2 = seq2 * attention_weights  # (len2, features)

        # 使用广播计算所有点对之间的距离
        # 扩展维度以便广播: (len1, 1, features) - (1, len2, features)
        diff = weighted_seq1[:, np.newaxis, :] - weighted_seq2[np.newaxis, :, :]  # (len1, len2, features)

        # 计算欧氏距离
        distance_matrix = np.sqrt(np.sum(diff ** 2, axis=2))  # (len1, len2)

        return distance_matrix

    def _compute_distance_matrix_fast(self, seq1, seq2, attention_weights):
        """
        快速距离矩阵计算（使用矩阵运算进一步优化）

        Args:
            seq1 (np.array): 第一个序列 (len1, features)
            seq2 (np.array): 第二个序列 (len2, features)
            attention_weights (np.array): 注意力权重 (features,)

        Returns:
            np.array: 距离矩阵 (len1, len2)
        """
        # 预先应用注意力权重
        weighted_seq1 = seq1 * attention_weights  # (len1, features)
        weighted_seq2 = seq2 * attention_weights  # (len2, features)

        # 使用矩阵运算计算距离矩阵
        # ||a - b||^2 = ||a||^2 + ||b||^2 - 2*a·b

        # 计算每个点的平方范数
        seq1_norm_sq = np.sum(weighted_seq1 ** 2, axis=1, keepdims=True)  # (len1, 1)
        seq2_norm_sq = np.sum(weighted_seq2 ** 2, axis=1, keepdims=True)  # (len2, 1)

        # 计算点积矩阵
        dot_product = np.dot(weighted_seq1, weighted_seq2.T)  # (len1, len2)

        # 计算距离矩阵
        distance_matrix_sq = seq1_norm_sq + seq2_norm_sq.T - 2 * dot_product

        # 确保非负（由于数值误差可能出现小的负值）
        distance_matrix_sq = np.maximum(distance_matrix_sq, 0)

        # 开平方得到欧氏距离
        distance_matrix = np.sqrt(distance_matrix_sq)

        return distance_matrix

    def _get_sequence_hash(self, seq):
        """
        计算序列的哈希值用于缓存

        Args:
            seq (np.array): 输入序列

        Returns:
            str: 序列的哈希值
        """
        # 使用序列的形状和部分数据计算哈希
        shape_str = str(seq.shape)
        # 取序列的几个关键点来计算哈希，避免对整个序列计算哈希的开销
        if len(seq) > 10:
            sample_indices = np.linspace(0, len(seq)-1, 10, dtype=int)
            sample_data = seq[sample_indices].flatten()
        else:
            sample_data = seq.flatten()

        # 将数据转换为字符串并计算哈希
        data_str = np.array2string(sample_data, precision=4, suppress_small=True)
        return f"{shape_str}_{hash(data_str)}"

    def _get_cached_similarity(self, seq1, seq2):
        """
        从缓存中获取相似度

        Args:
            seq1 (np.array): 第一个序列
            seq2 (np.array): 第二个序列

        Returns:
            float or None: 缓存的相似度值，如果不存在则返回None
        """
        if not self.enable_caching:
            return None

        hash1 = self._get_sequence_hash(seq1)
        hash2 = self._get_sequence_hash(seq2)

        # 尝试两种顺序的缓存键
        cache_key1 = f"{hash1}_{hash2}"
        cache_key2 = f"{hash2}_{hash1}"

        if cache_key1 in self.similarity_cache:
            self.cache_hits += 1
            return self.similarity_cache[cache_key1]
        elif cache_key2 in self.similarity_cache:
            self.cache_hits += 1
            return self.similarity_cache[cache_key2]

        self.cache_misses += 1
        return None

    def _cache_similarity(self, seq1, seq2, similarity):
        """
        缓存相似度计算结果

        Args:
            seq1 (np.array): 第一个序列
            seq2 (np.array): 第二个序列
            similarity (float): 相似度值
        """
        if not self.enable_caching:
            return

        hash1 = self._get_sequence_hash(seq1)
        hash2 = self._get_sequence_hash(seq2)
        cache_key = f"{hash1}_{hash2}"

        self.similarity_cache[cache_key] = similarity

        # 限制缓存大小，避免内存溢出
        if len(self.similarity_cache) > 10000:
            # 删除最旧的一半缓存项
            keys_to_remove = list(self.similarity_cache.keys())[:5000]
            for key in keys_to_remove:
                del self.similarity_cache[key]

    @staticmethod
    def _compute_dtw_path(distance_matrix):
        """
        使用动态规划计算DTW路径（自动选择是否使用numba加速）

        Args:
            distance_matrix (np.array): 距离矩阵

        Returns:
            tuple: (DTW距离, 累积成本矩阵)
        """
        if NUMBA_AVAILABLE:
            return AttentionDTW._compute_dtw_path_numba(distance_matrix)
        else:
            return AttentionDTW._compute_dtw_path_python(distance_matrix)

    @staticmethod
    def _compute_dtw_path_python(distance_matrix):
        """
        使用纯Python计算DTW路径
        """
        rows, cols = distance_matrix.shape

        # 初始化累积成本矩阵
        cost_matrix = np.full((rows + 1, cols + 1), np.inf)
        cost_matrix[0, 0] = 0

        # 填充累积成本矩阵
        for i in range(1, rows + 1):
            for j in range(1, cols + 1):
                cost = distance_matrix[i-1, j-1]
                cost_matrix[i, j] = cost + min(
                    cost_matrix[i-1, j],      # 插入
                    cost_matrix[i, j-1],      # 删除
                    cost_matrix[i-1, j-1]     # 匹配
                )

        return cost_matrix[rows, cols], cost_matrix[1:, 1:]

    @staticmethod
    def _compute_dtw_path_numba(distance_matrix):
        """
        使用numba加速计算DTW路径
        """
        if NUMBA_AVAILABLE:
            @jit(nopython=True)
            def _dtw_core(distance_matrix):
                rows, cols = distance_matrix.shape
                cost_matrix = np.full((rows + 1, cols + 1), np.inf)
                cost_matrix[0, 0] = 0

                for i in range(1, rows + 1):
                    for j in range(1, cols + 1):
                        cost = distance_matrix[i-1, j-1]
                        cost_matrix[i, j] = cost + min(
                            cost_matrix[i-1, j],
                            cost_matrix[i, j-1],
                            cost_matrix[i-1, j-1]
                        )

                return cost_matrix[rows, cols], cost_matrix[1:, 1:]

            return _dtw_core(distance_matrix)
        else:
            return AttentionDTW._compute_dtw_path_python(distance_matrix)
    
    def compute_similarity(self, seq1, seq2, return_path=False):
        """
        计算两个序列的DTW相似度（优化版本，支持缓存）

        Args:
            seq1 (np.array): 第一个序列
            seq2 (np.array): 第二个序列
            return_path (bool): 是否返回对齐路径

        Returns:
            float or tuple: DTW相似度（和可选的对齐路径）
        """
        # 检查缓存（仅当不需要返回路径时）
        if not return_path:
            cached_similarity = self._get_cached_similarity(seq1, seq2)
            if cached_similarity is not None:
                return cached_similarity

        # 转换为张量
        seq1_tensor = torch.FloatTensor(seq1).unsqueeze(0).to(self.device)
        seq2_tensor = torch.FloatTensor(seq2).unsqueeze(0).to(self.device)

        # 计算注意力权重
        with torch.no_grad():
            attention_weights1, _ = self.attention_model(seq1_tensor)
            attention_weights2, _ = self.attention_model(seq2_tensor)

            # 使用两个序列注意力权重的平均值
            attention_weights = (attention_weights1 + attention_weights2) / 2
            attention_weights = attention_weights.detach().cpu().numpy().flatten()

        # 计算距离矩阵（使用优化的方法）
        if self.use_fast_dtw:
            distance_matrix = self._compute_distance_matrix_fast(seq1, seq2, attention_weights)
        else:
            distance_matrix = self._compute_distance_matrix(seq1, seq2, attention_weights)

        # 计算DTW距离
        dtw_distance, cost_matrix = self._compute_dtw_path(distance_matrix)

        # 转换为相似度（使用负指数函数）
        similarity = np.exp(-dtw_distance / (len(seq1) + len(seq2)))

        # 缓存结果（仅当不需要返回路径时）
        if not return_path:
            self._cache_similarity(seq1, seq2, similarity)

        if return_path:
            # 回溯最优路径
            path = self._backtrack_path(cost_matrix)
            return similarity, path, attention_weights

        return similarity
    
    def _backtrack_path(self, cost_matrix):
        """
        回溯DTW最优对齐路径
        
        Args:
            cost_matrix (np.array): 累积成本矩阵
            
        Returns:
            list: 对齐路径
        """
        path = []
        i, j = cost_matrix.shape[0] - 1, cost_matrix.shape[1] - 1
        
        while i > 0 or j > 0:
            path.append((i, j))
            
            if i == 0:
                j -= 1
            elif j == 0:
                i -= 1
            else:
                # 选择成本最小的方向
                costs = [
                    cost_matrix[i-1, j-1],  # 对角线
                    cost_matrix[i-1, j],    # 上方
                    cost_matrix[i, j-1]     # 左方
                ]
                min_idx = np.argmin(costs)
                
                if min_idx == 0:
                    i, j = i-1, j-1
                elif min_idx == 1:
                    i -= 1
                else:
                    j -= 1
        
        path.append((0, 0))
        return path[::-1]
    
    def batch_compute_similarities(self, query_sequence, candidate_sequences, batch_size=32):
        """
        批量计算查询序列与候选序列的相似度（优化版本）

        Args:
            query_sequence (np.array): 查询序列
            candidate_sequences (list): 候选序列列表
            batch_size (int): 批处理大小

        Returns:
            np.array: 相似度数组
        """
        similarities = []
        total_sequences = len(candidate_sequences)

        # 预计算查询序列的注意力权重（避免重复计算）
        query_tensor = torch.FloatTensor(query_sequence).unsqueeze(0).to(self.device)
        with torch.no_grad():
            query_attention, _ = self.attention_model(query_tensor)
            query_attention = query_attention.detach().cpu().numpy().flatten()

        print(f"批量计算 {total_sequences} 个序列的相似度...")

        # 分批处理以优化内存使用
        for i in range(0, total_sequences, batch_size):
            batch_end = min(i + batch_size, total_sequences)
            batch_sequences = candidate_sequences[i:batch_end]
            batch_similarities = []

            # 批量计算候选序列的注意力权重
            if len(batch_sequences) > 1:
                batch_similarities = self._batch_compute_similarities_optimized(
                    query_sequence, query_attention, batch_sequences
                )
            else:
                # 单个序列，使用标准方法
                similarity = self.compute_similarity(query_sequence, batch_sequences[0])
                batch_similarities = [similarity]

            similarities.extend(batch_similarities)

            if (i // batch_size + 1) % 10 == 0:
                print(f"  已处理 {batch_end}/{total_sequences} 个序列")

        return np.array(similarities)

    def _batch_compute_similarities_optimized(self, query_sequence, query_attention, candidate_sequences):
        """
        优化的批量相似度计算

        Args:
            query_sequence (np.array): 查询序列
            query_attention (np.array): 预计算的查询序列注意力权重
            candidate_sequences (list): 候选序列列表

        Returns:
            list: 相似度列表
        """
        similarities = []

        # 批量计算候选序列的注意力权重
        candidate_tensors = []
        for seq in candidate_sequences:
            tensor = torch.FloatTensor(seq).unsqueeze(0).to(self.device)
            candidate_tensors.append(tensor)

        # 如果序列长度相同，可以进行真正的批处理
        if len(set(len(seq) for seq in candidate_sequences)) == 1:
            # 所有序列长度相同，可以批处理
            batch_tensor = torch.cat(candidate_tensors, dim=0)  # (batch_size, seq_len, features)

            with torch.no_grad():
                batch_attention, _ = self.attention_model(batch_tensor)
                batch_attention = batch_attention.detach().cpu().numpy()  # (batch_size, features)

            # 批量计算相似度
            for i, candidate_seq in enumerate(candidate_sequences):
                candidate_attention = batch_attention[i]
                avg_attention = (query_attention + candidate_attention) / 2

                # 使用快速距离计算
                if self.use_fast_dtw:
                    distance_matrix = self._compute_distance_matrix_fast(
                        query_sequence, candidate_seq, avg_attention
                    )
                else:
                    distance_matrix = self._compute_distance_matrix(
                        query_sequence, candidate_seq, avg_attention
                    )

                dtw_distance, _ = self._compute_dtw_path(distance_matrix)
                similarity = np.exp(-dtw_distance / (len(query_sequence) + len(candidate_seq)))
                similarities.append(similarity)
        else:
            # 序列长度不同，逐个处理但复用查询注意力权重
            for candidate_seq in candidate_sequences:
                candidate_tensor = torch.FloatTensor(candidate_seq).unsqueeze(0).to(self.device)

                with torch.no_grad():
                    candidate_attention, _ = self.attention_model(candidate_tensor)
                    candidate_attention = candidate_attention.detach().cpu().numpy().flatten()

                avg_attention = (query_attention + candidate_attention) / 2

                # 使用快速距离计算
                if self.use_fast_dtw:
                    distance_matrix = self._compute_distance_matrix_fast(
                        query_sequence, candidate_seq, avg_attention
                    )
                else:
                    distance_matrix = self._compute_distance_matrix(
                        query_sequence, candidate_seq, avg_attention
                    )

                dtw_distance, _ = self._compute_dtw_path(distance_matrix)
                similarity = np.exp(-dtw_distance / (len(query_sequence) + len(candidate_seq)))
                similarities.append(similarity)

        return similarities

    def get_cache_stats(self):
        """
        获取缓存统计信息

        Returns:
            dict: 缓存统计信息
        """
        if not self.enable_caching:
            return {"caching_enabled": False}

        total_requests = self.cache_hits + self.cache_misses
        hit_rate = self.cache_hits / total_requests if total_requests > 0 else 0

        return {
            "caching_enabled": True,
            "cache_size": len(self.similarity_cache),
            "cache_hits": self.cache_hits,
            "cache_misses": self.cache_misses,
            "hit_rate": hit_rate,
            "total_requests": total_requests
        }

    def clear_cache(self):
        """
        清空缓存
        """
        if self.enable_caching:
            self.similarity_cache.clear()
            self.attention_cache.clear()
            self.cache_hits = 0
            self.cache_misses = 0
            print("缓存已清空")

    def set_fast_mode(self, use_fast=True):
        """
        设置是否使用快速模式

        Args:
            use_fast (bool): 是否使用快速DTW计算
        """
        self.use_fast_dtw = use_fast
        print(f"快速DTW模式: {'启用' if use_fast else '禁用'}")


class SimilarityBasedDatasetBuilder:
    """
    基于相似度的个性化数据集构建器
    """
    
    def __init__(self, attention_dtw, window_size=50):
        """
        初始化数据集构建器
        
        Args:
            attention_dtw (AttentionDTW): 注意力DTW实例
            window_size (int): 滑动窗口大小
        """
        self.attention_dtw = attention_dtw
        self.window_size = window_size
        
    def create_sliding_windows(self, sequences, rul_labels):
        """
        创建滑动窗口数据集
        
        Args:
            sequences (list): 序列列表
            rul_labels (list): RUL标签列表
            
        Returns:
            tuple: (窗口列表, 窗口RUL标签列表)
        """
        windows = []
        window_ruls = []
        
        for seq, rul_seq in zip(sequences, rul_labels):
            seq_len = len(seq)
            
            # 创建滑动窗口
            for i in range(seq_len - self.window_size + 1):
                window = seq[i:i + self.window_size]
                window_rul = rul_seq[i + self.window_size - 1]  # 窗口末尾的RUL
                
                windows.append(window)
                window_ruls.append(window_rul)
        
        return windows, window_ruls
    
    def build_personalized_dataset(self, test_sequence, train_windows, train_window_ruls, M=100):
        """
        构建个性化数据集
        
        Args:
            test_sequence (np.array): 测试序列
            train_windows (list): 训练窗口列表
            train_window_ruls (list): 训练窗口RUL列表
            M (int): 选择的相似窗口数量
            
        Returns:
            tuple: (个性化训练数据, 个性化RUL标签)
        """
        # 截取测试序列的尾部窗口
        test_window = test_sequence[-self.window_size:]
        
        # 计算与所有训练窗口的相似度
        print(f"计算与 {len(train_windows)} 个训练窗口的相似度...")
        similarities = self.attention_dtw.batch_compute_similarities(test_window, train_windows)
        
        # 选择相似度最高的M个窗口
        top_indices = np.argsort(similarities)[-M:]
        
        personalized_data = [train_windows[i] for i in top_indices]
        personalized_ruls = [train_window_ruls[i] for i in top_indices]
        
        print(f"构建了包含 {len(personalized_data)} 个样本的个性化数据集")
        print(f"平均相似度: {np.mean(similarities[top_indices]):.4f}")
        
        return personalized_data, personalized_ruls, similarities[top_indices]
