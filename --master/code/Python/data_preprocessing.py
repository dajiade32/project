"""
数据预处理模块 - FAR方法实现
实现功能对齐重采样(Functional Alignment Resampling)方法
结合LOWESS和三次自然样条对CMAPSS数据进行连续化重构与平滑处理
"""

import numpy as np
import pandas as pd
from scipy import interpolate
from scipy.signal import savgol_filter
from sklearn.preprocessing import StandardScaler, MinMaxScaler
from sklearn.feature_selection import mutual_info_regression
from sklearn.metrics import mutual_info_score
import matplotlib.pyplot as plt
from statsmodels.nonparametric.smoothers_lowess import lowess
import warnings
warnings.filterwarnings('ignore')

class FARProcessor:
    """
    功能对齐重采样(FAR)处理器
    用于将离散时间序列转换为平滑的连续信号，保留低频趋势特征并抑制高频噪声
    """
    
    def __init__(self, lowess_frac=0.3, spline_smoothing=0.1, target_length=None,
                 enable_feature_selection=True, max_features=15, min_variance_threshold=0.01):
        """
        初始化FAR处理器

        Args:
            lowess_frac (float): LOWESS平滑参数，控制局部回归的邻域大小
            spline_smoothing (float): 样条平滑参数，控制拟合的平滑程度
            target_length (int): 目标序列长度，用于统一不同长度的时间序列
            enable_feature_selection (bool): 是否启用智能特征选择
            max_features (int): 最大保留特征数量
            min_variance_threshold (float): 最小方差阈值，低于此值的特征将被过滤
        """
        self.lowess_frac = lowess_frac
        self.spline_smoothing = spline_smoothing
        self.target_length = target_length
        self.scalers = {}  # 存储每个特征的标准化器

        # 智能特征选择参数
        self.enable_feature_selection = enable_feature_selection
        self.max_features = max_features
        self.min_variance_threshold = min_variance_threshold
        self.feature_importance_scores = {}
        self.selected_feature_indices = None
        self.feature_selection_fitted = False
        
    def _apply_lowess_smoothing(self, data, time_points):
        """
        应用LOWESS平滑算法
        
        Args:
            data (np.array): 输入时间序列数据
            time_points (np.array): 时间点
            
        Returns:
            np.array: 平滑后的数据
        """
        try:
            # 使用LOWESS进行局部加权回归平滑
            smoothed = lowess(data, time_points, frac=self.lowess_frac, return_sorted=False)
            return smoothed
        except Exception as e:
            print(f"LOWESS平滑失败: {e}")
            # 如果LOWESS失败，使用Savitzky-Golay滤波器作为备选
            window_length = min(len(data) // 4, 51)
            if window_length % 2 == 0:
                window_length += 1
            if window_length >= 3:
                return savgol_filter(data, window_length, 3)
            else:
                return data
    
    def _apply_spline_interpolation(self, data, time_points, target_points):
        """
        应用三次自然样条插值
        
        Args:
            data (np.array): 输入数据
            time_points (np.array): 原始时间点
            target_points (np.array): 目标时间点
            
        Returns:
            np.array: 插值后的数据
        """
        try:
            # 创建三次样条插值器
            spline = interpolate.UnivariateSpline(time_points, data, s=self.spline_smoothing)
            # 在目标时间点进行插值
            interpolated = spline(target_points)
            return interpolated
        except Exception as e:
            print(f"样条插值失败: {e}")
            # 如果样条插值失败，使用线性插值作为备选
            return np.interp(target_points, time_points, data)
    
    def _normalize_sequence_length(self, sequences):
        """
        统一序列长度
        
        Args:
            sequences (list): 不同长度的序列列表
            
        Returns:
            list: 统一长度的序列列表
        """
        if self.target_length is None:
            # 如果未指定目标长度，使用中位数长度
            lengths = [len(seq) for seq in sequences]
            self.target_length = int(np.median(lengths))
        
        normalized_sequences = []
        for seq in sequences:
            if len(seq) == 0:
                continue
                
            original_time = np.arange(len(seq))
            target_time = np.linspace(0, len(seq)-1, self.target_length)
            
            # 对每个特征维度进行插值
            if seq.ndim == 1:
                normalized_seq = self._apply_spline_interpolation(seq, original_time, target_time)
            else:
                normalized_seq = np.zeros((self.target_length, seq.shape[1]))
                for feature_idx in range(seq.shape[1]):
                    normalized_seq[:, feature_idx] = self._apply_spline_interpolation(
                        seq[:, feature_idx], original_time, target_time
                    )
            
            normalized_sequences.append(normalized_seq)
        
        return normalized_sequences
    
    def process_single_sequence(self, sequence, feature_names=None):
        """
        处理单个时间序列
        
        Args:
            sequence (np.array): 输入时间序列 (time_steps, features)
            feature_names (list): 特征名称列表
            
        Returns:
            np.array: 处理后的时间序列
        """
        if len(sequence) == 0:
            return sequence
        
        time_points = np.arange(len(sequence))
        processed_sequence = np.zeros_like(sequence)
        
        # 对每个特征维度分别处理
        if sequence.ndim == 1:
            # 一维序列
            smoothed = self._apply_lowess_smoothing(sequence, time_points)
            processed_sequence = smoothed
        else:
            # 多维序列
            for feature_idx in range(sequence.shape[1]):
                feature_data = sequence[:, feature_idx]
                # 应用LOWESS平滑
                smoothed = self._apply_lowess_smoothing(feature_data, time_points)
                processed_sequence[:, feature_idx] = smoothed
        
        return processed_sequence
    
    def fit_transform(self, sequences, feature_names=None, rul_labels=None):
        """
        拟合并转换多个时间序列，包含智能特征选择

        Args:
            sequences (list): 时间序列列表
            feature_names (list): 特征名称列表
            rul_labels (list): RUL标签列表（用于特征选择）

        Returns:
            list: 处理后的时间序列列表
        """
        print("开始FAR处理...")

        # 首先对每个序列进行平滑处理
        smoothed_sequences = []
        for i, seq in enumerate(sequences):
            if i % 50 == 0:
                print(f"处理序列 {i+1}/{len(sequences)}")

            processed_seq = self.process_single_sequence(seq, feature_names)
            smoothed_sequences.append(processed_seq)

        # 统一序列长度
        print("统一序列长度...")
        normalized_sequences = self._normalize_sequence_length(smoothed_sequences)

        # 智能特征选择（如果启用且提供了RUL标签）
        if self.enable_feature_selection and rul_labels is not None:
            print("执行智能特征选择...")
            self.analyze_feature_importance(normalized_sequences, rul_labels, feature_names)

            # 应用特征选择
            selected_sequences = self.apply_feature_selection(normalized_sequences)

            # 更新特征名称列表
            if feature_names is not None:
                selected_feature_names = [feature_names[i] for i in self.selected_feature_indices]
            else:
                selected_feature_names = None
        else:
            selected_sequences = normalized_sequences
            selected_feature_names = feature_names
            if self.enable_feature_selection:
                print("警告: 未提供RUL标签，跳过特征选择步骤")

        # 特征标准化
        print("特征标准化...")
        standardized_sequences = self._standardize_features(selected_sequences, selected_feature_names)

        print("FAR处理完成!")
        if self.enable_feature_selection and hasattr(self, 'selected_feature_indices'):
            print(f"特征选择结果: 从 {len(feature_names) if feature_names else 'N/A'} 个特征中选择了 {len(self.selected_feature_indices)} 个")

        return standardized_sequences
    
    def _standardize_features(self, sequences, feature_names=None):
        """
        对特征进行标准化
        
        Args:
            sequences (list): 序列列表
            feature_names (list): 特征名称列表
            
        Returns:
            list: 标准化后的序列列表
        """
        if len(sequences) == 0:
            return sequences
        
        # 将所有序列合并以计算全局统计量
        all_data = np.vstack(sequences)
        n_features = all_data.shape[1] if all_data.ndim > 1 else 1
        
        # 为每个特征创建标准化器
        standardized_sequences = []
        
        if all_data.ndim == 1:
            # 一维数据
            scaler = StandardScaler()
            scaler.fit(all_data.reshape(-1, 1))
            self.scalers['feature_0'] = scaler
            
            for seq in sequences:
                standardized_seq = scaler.transform(seq.reshape(-1, 1)).flatten()
                standardized_sequences.append(standardized_seq)
        else:
            # 多维数据
            for feature_idx in range(n_features):
                feature_name = feature_names[feature_idx] if feature_names else f'feature_{feature_idx}'
                scaler = StandardScaler()
                feature_data = all_data[:, feature_idx].reshape(-1, 1)
                scaler.fit(feature_data)
                self.scalers[feature_name] = scaler
            
            for seq in sequences:
                standardized_seq = np.zeros_like(seq)
                for feature_idx in range(n_features):
                    feature_name = feature_names[feature_idx] if feature_names else f'feature_{feature_idx}'
                    scaler = self.scalers[feature_name]
                    standardized_seq[:, feature_idx] = scaler.transform(
                        seq[:, feature_idx].reshape(-1, 1)
                    ).flatten()
                standardized_sequences.append(standardized_seq)
        
        return standardized_sequences

    def analyze_feature_importance(self, sequences, rul_labels, feature_names=None):
        """
        分析特征重要性并选择最相关的特征

        Args:
            sequences (list): 时间序列列表
            rul_labels (list): RUL标签列表
            feature_names (list): 特征名称列表

        Returns:
            dict: 特征重要性分析结果
        """
        print("开始特征重要性分析...")

        if len(sequences) == 0:
            return {}

        # 将所有序列和标签合并
        all_sequences = []
        all_ruls = []

        for seq, rul_seq in zip(sequences, rul_labels):
            if len(seq) == 0 or len(rul_seq) == 0:
                continue

            # 确保序列和RUL长度匹配
            min_len = min(len(seq), len(rul_seq))
            if min_len > 0:
                all_sequences.append(seq[:min_len])
                all_ruls.extend(rul_seq[:min_len])

        if len(all_sequences) == 0:
            print("警告: 没有有效的序列数据用于特征分析")
            return {}

        # 合并所有数据
        X = np.vstack(all_sequences)
        y = np.array(all_ruls)

        n_features = X.shape[1]
        if feature_names is None:
            feature_names = [f'feature_{i}' for i in range(n_features)]

        # 1. 方差分析 - 过滤低方差特征
        feature_variances = np.var(X, axis=0)
        variance_mask = feature_variances > self.min_variance_threshold

        print(f"方差过滤: {np.sum(~variance_mask)} 个特征被过滤 (方差 < {self.min_variance_threshold})")

        # 2. 相关性分析 - 计算与RUL的相关性
        correlations = []
        for i in range(n_features):
            if variance_mask[i]:
                corr = np.abs(np.corrcoef(X[:, i], y)[0, 1])
                correlations.append(corr if not np.isnan(corr) else 0)
            else:
                correlations.append(0)

        correlations = np.array(correlations)

        # 3. 互信息分析 - 计算与RUL的互信息
        mutual_info_scores = np.zeros(n_features)
        valid_features = np.where(variance_mask)[0]

        if len(valid_features) > 0:
            try:
                # 对有效特征计算互信息
                X_valid = X[:, valid_features]
                mi_scores = mutual_info_regression(X_valid, y, random_state=42)
                mutual_info_scores[valid_features] = mi_scores
            except Exception as e:
                print(f"互信息计算失败: {e}")
                mutual_info_scores = correlations  # 使用相关性作为备选

        # 4. 综合评分 - 结合方差、相关性和互信息
        # 归一化各项指标
        norm_variance = (feature_variances - np.min(feature_variances)) / (np.max(feature_variances) - np.min(feature_variances) + 1e-8)
        norm_correlation = correlations / (np.max(correlations) + 1e-8)
        norm_mutual_info = mutual_info_scores / (np.max(mutual_info_scores) + 1e-8)

        # 综合评分 (权重可调整)
        composite_scores = (0.3 * norm_variance + 0.4 * norm_correlation + 0.3 * norm_mutual_info) * variance_mask

        # 选择最重要的特征
        if self.enable_feature_selection:
            # 按综合评分排序
            sorted_indices = np.argsort(composite_scores)[::-1]
            selected_indices = sorted_indices[:min(self.max_features, len(sorted_indices))]
            selected_indices = selected_indices[composite_scores[selected_indices] > 0]  # 只选择评分大于0的特征

            self.selected_feature_indices = sorted(selected_indices)
            print(f"智能特征选择: 从 {n_features} 个特征中选择了 {len(self.selected_feature_indices)} 个最重要的特征")
        else:
            self.selected_feature_indices = list(range(n_features))

        # 存储特征重要性信息
        self.feature_importance_scores = {
            'feature_names': [feature_names[i] for i in range(len(feature_names))],
            'variances': feature_variances,
            'correlations': correlations,
            'mutual_info': mutual_info_scores,
            'composite_scores': composite_scores,
            'selected_indices': self.selected_feature_indices,
            'selected_features': [feature_names[i] for i in self.selected_feature_indices]
        }

        self.feature_selection_fitted = True

        print("特征重要性分析完成!")
        print(f"选择的特征: {self.feature_importance_scores['selected_features']}")

        return self.feature_importance_scores

    def apply_feature_selection(self, sequences):
        """
        应用特征选择到序列数据

        Args:
            sequences (list): 输入序列列表

        Returns:
            list: 特征选择后的序列列表
        """
        if not self.feature_selection_fitted or self.selected_feature_indices is None:
            print("警告: 特征选择尚未拟合，返回原始序列")
            return sequences

        if not self.enable_feature_selection:
            return sequences

        selected_sequences = []
        for seq in sequences:
            if seq.ndim == 1:
                # 一维序列，无法进行特征选择
                selected_sequences.append(seq)
            else:
                # 多维序列，选择指定的特征
                selected_seq = seq[:, self.selected_feature_indices]
                selected_sequences.append(selected_seq)

        return selected_sequences

    def transform(self, sequences, feature_names=None):
        """
        使用已拟合的参数转换新序列
        
        Args:
            sequences (list): 新的时间序列列表
            feature_names (list): 特征名称列表
            
        Returns:
            list: 处理后的时间序列列表
        """
        # 对每个序列进行平滑处理
        smoothed_sequences = []
        for seq in sequences:
            processed_seq = self.process_single_sequence(seq, feature_names)
            smoothed_sequences.append(processed_seq)
        
        # 统一序列长度
        normalized_sequences = self._normalize_sequence_length(smoothed_sequences)
        
        # 应用特征选择（如果已拟合）
        if self.feature_selection_fitted and self.enable_feature_selection:
            selected_sequences = self.apply_feature_selection(normalized_sequences)
        else:
            selected_sequences = normalized_sequences

        # 使用已拟合的标准化器进行标准化
        standardized_sequences = []
        for seq in selected_sequences:
            if seq.ndim == 1:
                scaler = self.scalers['feature_0']
                standardized_seq = scaler.transform(seq.reshape(-1, 1)).flatten()
                standardized_sequences.append(standardized_seq)
            else:
                standardized_seq = np.zeros_like(seq)
                for feature_idx in range(seq.shape[1]):
                    # Use the selected feature names or generate default names
                    if (hasattr(self, 'feature_importance_scores') and
                        self.feature_importance_scores and
                        feature_idx < len(self.feature_importance_scores['selected_features'])):
                        feature_name = self.feature_importance_scores['selected_features'][feature_idx]
                    elif feature_names and feature_idx < len(feature_names):
                        feature_name = feature_names[feature_idx]
                    else:
                        feature_name = f'feature_{feature_idx}'

                    if feature_name in self.scalers:
                        scaler = self.scalers[feature_name]
                        standardized_seq[:, feature_idx] = scaler.transform(
                            seq[:, feature_idx].reshape(-1, 1)
                        ).flatten()
                    else:
                        # If scaler not found, use the sequence as is (already normalized)
                        standardized_seq[:, feature_idx] = seq[:, feature_idx]

                standardized_sequences.append(standardized_seq)
        
        return standardized_sequences


class CMAPSSDataLoader:
    """
    CMAPSS数据集加载器
    负责加载和预处理CMAPSS数据集
    """
    
    def __init__(self, data_path="./data"):
        """
        初始化数据加载器
        
        Args:
            data_path (str): 数据文件路径
        """
        self.data_path = data_path
        self.feature_names = [
            'unit_id', 'cycle', 'setting1', 'setting2', 'setting3',
            'sensor1', 'sensor2', 'sensor3', 'sensor4', 'sensor5',
            'sensor6', 'sensor7', 'sensor8', 'sensor9', 'sensor10',
            'sensor11', 'sensor12', 'sensor13', 'sensor14', 'sensor15',
            'sensor16', 'sensor17', 'sensor18', 'sensor19', 'sensor20', 'sensor21'
        ]
        # 选择有效的传感器特征（去除常数特征和设置参数）
        self.selected_features = [
            'sensor2', 'sensor3', 'sensor4', 'sensor6', 'sensor7', 'sensor8',
            'sensor9', 'sensor11', 'sensor12', 'sensor13', 'sensor14', 'sensor15',
            'sensor17', 'sensor20', 'sensor21'
        ]
        # 存储原始的完整特征列表
        self.original_selected_features = self.selected_features.copy()

    def update_selected_features_from_far_processor(self, far_processor):
        """
        根据FAR处理器的智能特征选择结果更新selected_features

        Args:
            far_processor (FARProcessor): 已完成特征选择的FAR处理器
        """
        if (hasattr(far_processor, 'feature_selection_fitted') and
            far_processor.feature_selection_fitted and
            hasattr(far_processor, 'selected_feature_indices') and
            far_processor.selected_feature_indices is not None):

            # 根据选择的特征索引更新selected_features
            original_features = self.original_selected_features
            self.selected_features = [original_features[i] for i in far_processor.selected_feature_indices
                                    if i < len(original_features)]

            print(f"根据智能特征选择更新selected_features:")
            print(f"原始特征数量: {len(original_features)}")
            print(f"选择特征数量: {len(self.selected_features)}")
            print(f"选择的特征: {self.selected_features}")
        else:
            print("FAR处理器尚未完成特征选择，保持原始特征列表")

    def load_data(self, dataset_name="FD001"):
        """
        加载指定的CMAPSS数据集

        Args:
            dataset_name (str): 数据集名称 (FD001, FD002, FD003, FD004)

        Returns:
            tuple: (训练数据, 测试数据, 测试RUL标签)
        """
        print(f"加载CMAPSS {dataset_name}数据集...")

        # 加载训练数据
        train_file = f"{self.data_path}/train_{dataset_name}.txt"
        train_data = pd.read_csv(train_file, sep=' ', header=None, index_col=False)
        train_data = train_data.dropna(axis=1)  # 先删除空列

        # 检查列数是否匹配
        if train_data.shape[1] != len(self.feature_names):
            print(f"警告: 训练数据有 {train_data.shape[1]} 列，但feature_names有 {len(self.feature_names)} 个名称")
            # 动态调整feature_names
            if train_data.shape[1] < len(self.feature_names):
                self.feature_names = self.feature_names[:train_data.shape[1]]
            else:
                # 如果数据列数更多，添加额外的列名
                extra_cols = [f'extra_col_{i}' for i in range(len(self.feature_names), train_data.shape[1])]
                self.feature_names = self.feature_names + extra_cols

        train_data.columns = self.feature_names

        # 加载测试数据
        test_file = f"{self.data_path}/test_{dataset_name}.txt"
        test_data = pd.read_csv(test_file, sep=' ', header=None, index_col=False)
        test_data = test_data.dropna(axis=1)  # 先删除空列

        # 确保测试数据的列数与训练数据一致
        if test_data.shape[1] != len(self.feature_names):
            print(f"警告: 测试数据有 {test_data.shape[1]} 列，但期望 {len(self.feature_names)} 列")
            # 如果测试数据列数不同，截取或填充到相同长度
            if test_data.shape[1] < len(self.feature_names):
                # 如果测试数据列数较少，只使用对应的feature_names
                test_data.columns = self.feature_names[:test_data.shape[1]]
            else:
                # 如果测试数据列数较多，截取前面的列
                test_data = test_data.iloc[:, :len(self.feature_names)]
                test_data.columns = self.feature_names
        else:
            test_data.columns = self.feature_names

        # 加载测试RUL标签
        rul_file = f"{self.data_path}/RUL_{dataset_name}.txt"
        test_rul = pd.read_csv(rul_file, header=None).values.flatten()

        print(f"训练数据形状: {train_data.shape}")
        print(f"测试数据形状: {test_data.shape}")
        print(f"测试RUL标签数量: {len(test_rul)}")
        print(f"实际使用的特征名称数量: {len(self.feature_names)}")

        return train_data, test_data, test_rul
    
    def extract_sequences(self, data, max_rul=125):
        """
        从数据中提取时间序列和RUL标签
        
        Args:
            data (pd.DataFrame): 输入数据
            max_rul (int): 最大RUL值，用于截断过长的序列
            
        Returns:
            tuple: (序列列表, RUL标签列表)
        """
        sequences = []
        rul_labels = []
        
        # 按设备ID分组
        for unit_id in data['unit_id'].unique():
            unit_data = data[data['unit_id'] == unit_id].sort_values('cycle')
            
            # 提取选定的传感器特征
            feature_data = unit_data[self.selected_features].values
            
            # 计算RUL标签
            max_cycle = unit_data['cycle'].max()
            unit_rul = []
            for cycle in unit_data['cycle']:
                rul = max_cycle - cycle
                # 应用RUL截断
                rul = min(rul, max_rul)
                unit_rul.append(rul)
            
            sequences.append(feature_data)
            rul_labels.append(np.array(unit_rul))
        
        print(f"提取了 {len(sequences)} 个设备序列")
        return sequences, rul_labels
    
    def prepare_test_sequences(self, test_data, test_rul):
        """
        准备测试序列数据
        
        Args:
            test_data (pd.DataFrame): 测试数据
            test_rul (np.array): 测试RUL标签
            
        Returns:
            tuple: (测试序列列表, 真实RUL标签)
        """
        test_sequences = []
        
        # 按设备ID分组
        for i, unit_id in enumerate(test_data['unit_id'].unique()):
            unit_data = test_data[test_data['unit_id'] == unit_id].sort_values('cycle')
            
            # 提取选定的传感器特征
            feature_data = unit_data[self.selected_features].values
            test_sequences.append(feature_data)
        
        print(f"准备了 {len(test_sequences)} 个测试序列")
        return test_sequences, test_rul
