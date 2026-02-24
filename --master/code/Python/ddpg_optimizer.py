"""
DDPG强化学习模块
实现深度确定性策略梯度算法，用于自适应调整时间窗口长度L和数据集大小M
"""

import torch
import torch.nn as nn
import torch.nn.functional as F
import numpy as np
import random
from collections import deque
import matplotlib.pyplot as plt

class OrnsteinUhlenbeckNoise:
    """
    Ornstein-Uhlenbeck噪声过程
    用于DDPG的探索策略
    """
    
    def __init__(self, size, mu=0.0, theta=0.15, sigma=0.2):
        """
        初始化OU噪声
        
        Args:
            size (int): 动作空间大小
            mu (float): 均值
            theta (float): 回归速度
            sigma (float): 噪声强度
        """
        self.size = size
        self.mu = mu
        self.theta = theta
        self.sigma = sigma
        self.state = np.ones(self.size) * self.mu
        
    def reset(self):
        """重置噪声状态"""
        self.state = np.ones(self.size) * self.mu
        
    def sample(self):
        """采样噪声"""
        dx = self.theta * (self.mu - self.state) + self.sigma * np.random.randn(self.size)
        self.state += dx
        return self.state


class ReplayBuffer:
    """
    经验回放缓冲区
    """
    
    def __init__(self, capacity=100000):
        """
        初始化回放缓冲区
        
        Args:
            capacity (int): 缓冲区容量
        """
        self.buffer = deque(maxlen=capacity)
        
    def push(self, state, action, reward, next_state, done):
        """
        添加经验到缓冲区
        
        Args:
            state: 当前状态
            action: 执行的动作
            reward: 获得的奖励
            next_state: 下一个状态
            done: 是否结束
        """
        self.buffer.append((state, action, reward, next_state, done))
        
    def sample(self, batch_size):
        """
        从缓冲区采样批次数据
        
        Args:
            batch_size (int): 批次大小
            
        Returns:
            tuple: 批次数据
        """
        batch = random.sample(self.buffer, batch_size)
        state, action, reward, next_state, done = map(np.stack, zip(*batch))
        return state, action, reward, next_state, done
    
    def __len__(self):
        return len(self.buffer)


class Actor(nn.Module):
    """
    Actor网络
    输出连续动作（L和M的调整值）
    """
    
    def __init__(self, state_dim, action_dim, hidden_dim=256, max_action=1.0):
        """
        初始化Actor网络
        
        Args:
            state_dim (int): 状态维度
            action_dim (int): 动作维度
            hidden_dim (int): 隐藏层维度
            max_action (float): 最大动作值
        """
        super(Actor, self).__init__()
        
        self.max_action = max_action
        
        self.network = nn.Sequential(
            nn.Linear(state_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, action_dim),
            nn.Tanh()
        )
        
    def forward(self, state):
        """
        前向传播
        
        Args:
            state (torch.Tensor): 输入状态
            
        Returns:
            torch.Tensor: 输出动作
        """
        return self.max_action * self.network(state)


class Critic(nn.Module):
    """
    Critic网络
    评估状态-动作对的Q值
    """
    
    def __init__(self, state_dim, action_dim, hidden_dim=256):
        """
        初始化Critic网络
        
        Args:
            state_dim (int): 状态维度
            action_dim (int): 动作维度
            hidden_dim (int): 隐藏层维度
        """
        super(Critic, self).__init__()
        
        # Q1网络
        self.q1 = nn.Sequential(
            nn.Linear(state_dim + action_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 1)
        )
        
        # Q2网络（双Q学习）
        self.q2 = nn.Sequential(
            nn.Linear(state_dim + action_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 1)
        )
        
    def forward(self, state, action):
        """
        前向传播
        
        Args:
            state (torch.Tensor): 输入状态
            action (torch.Tensor): 输入动作
            
        Returns:
            tuple: (Q1值, Q2值)
        """
        state_action = torch.cat([state, action], dim=1)
        q1 = self.q1(state_action)
        q2 = self.q2(state_action)
        return q1, q2
    
    def q1_forward(self, state, action):
        """只计算Q1值"""
        state_action = torch.cat([state, action], dim=1)
        return self.q1(state_action)


class DDPGAgent:
    """
    DDPG智能体
    用于自适应调整时间窗口长度L和数据集大小M
    """
    
    def __init__(self, state_dim, action_dim, device='cpu', lr_actor=1e-4, lr_critic=1e-3):
        """
        初始化DDPG智能体
        
        Args:
            state_dim (int): 状态维度
            action_dim (int): 动作维度（2：L和M的调整）
            device (str): 计算设备
            lr_actor (float): Actor学习率
            lr_critic (float): Critic学习率
        """
        self.device = device
        self.action_dim = action_dim
        
        # 网络初始化
        self.actor = Actor(state_dim, action_dim).to(device)
        self.actor_target = Actor(state_dim, action_dim).to(device)
        self.critic = Critic(state_dim, action_dim).to(device)
        self.critic_target = Critic(state_dim, action_dim).to(device)
        
        # 复制参数到目标网络
        self.actor_target.load_state_dict(self.actor.state_dict())
        self.critic_target.load_state_dict(self.critic.state_dict())
        
        # 优化器
        self.actor_optimizer = torch.optim.Adam(self.actor.parameters(), lr=lr_actor)
        self.critic_optimizer = torch.optim.Adam(self.critic.parameters(), lr=lr_critic)
        
        # 经验回放缓冲区
        self.replay_buffer = ReplayBuffer()
        
        # 噪声过程
        self.noise = OrnsteinUhlenbeckNoise(action_dim)
        
        # 超参数
        self.gamma = 0.99  # 折扣因子
        self.tau = 0.005   # 软更新参数
        self.batch_size = 64
        
        # 训练统计
        self.training_stats = {
            'actor_loss': [],
            'critic_loss': [],
            'q_values': [],
            'rewards': []
        }
        
    def select_action(self, state, add_noise=True):
        """
        选择动作
        
        Args:
            state (np.array): 当前状态
            add_noise (bool): 是否添加噪声
            
        Returns:
            np.array: 选择的动作
        """
        state = torch.FloatTensor(state).unsqueeze(0).to(self.device)
        
        with torch.no_grad():
            action = self.actor(state).cpu().numpy().flatten()
        
        if add_noise:
            action += self.noise.sample()
            action = np.clip(action, -1, 1)
        
        return action
    
    def store_transition(self, state, action, reward, next_state, done):
        """
        存储转移经验
        
        Args:
            state: 当前状态
            action: 执行的动作
            reward: 获得的奖励
            next_state: 下一个状态
            done: 是否结束
        """
        self.replay_buffer.push(state, action, reward, next_state, done)
    
    def update(self):
        """
        更新网络参数
        
        Returns:
            dict: 训练统计信息
        """
        if len(self.replay_buffer) < self.batch_size:
            return None
        
        # 从经验回放缓冲区采样
        state, action, reward, next_state, done = self.replay_buffer.sample(self.batch_size)
        
        state = torch.FloatTensor(state).to(self.device)
        action = torch.FloatTensor(action).to(self.device)
        reward = torch.FloatTensor(reward).unsqueeze(1).to(self.device)
        next_state = torch.FloatTensor(next_state).to(self.device)
        done = torch.FloatTensor(done).unsqueeze(1).to(self.device)
        
        # 更新Critic网络
        with torch.no_grad():
            next_action = self.actor_target(next_state)
            target_q1, target_q2 = self.critic_target(next_state, next_action)
            target_q = torch.min(target_q1, target_q2)
            target_q = reward + (1 - done) * self.gamma * target_q
        
        current_q1, current_q2 = self.critic(state, action)
        critic_loss = F.mse_loss(current_q1, target_q) + F.mse_loss(current_q2, target_q)
        
        self.critic_optimizer.zero_grad()
        critic_loss.backward()
        self.critic_optimizer.step()
        
        # 更新Actor网络
        actor_loss = -self.critic.q1_forward(state, self.actor(state)).mean()
        
        self.actor_optimizer.zero_grad()
        actor_loss.backward()
        self.actor_optimizer.step()
        
        # 软更新目标网络
        self._soft_update(self.actor, self.actor_target)
        self._soft_update(self.critic, self.critic_target)
        
        # 记录统计信息
        stats = {
            'actor_loss': actor_loss.item(),
            'critic_loss': critic_loss.item(),
            'q_value': current_q1.mean().item()
        }
        
        self.training_stats['actor_loss'].append(stats['actor_loss'])
        self.training_stats['critic_loss'].append(stats['critic_loss'])
        self.training_stats['q_values'].append(stats['q_value'])
        
        return stats
    
    def _soft_update(self, source, target):
        """
        软更新目标网络
        
        Args:
            source: 源网络
            target: 目标网络
        """
        for target_param, source_param in zip(target.parameters(), source.parameters()):
            target_param.data.copy_(
                self.tau * source_param.data + (1 - self.tau) * target_param.data
            )
    
    def save_models(self, filepath_prefix):
        """
        保存模型
        
        Args:
            filepath_prefix (str): 文件路径前缀
        """
        torch.save(self.actor.state_dict(), f"{filepath_prefix}_actor.pth")
        torch.save(self.critic.state_dict(), f"{filepath_prefix}_critic.pth")
        
    def load_models(self, filepath_prefix):
        """
        加载模型
        
        Args:
            filepath_prefix (str): 文件路径前缀
        """
        self.actor.load_state_dict(torch.load(f"{filepath_prefix}_actor.pth"))
        self.critic.load_state_dict(torch.load(f"{filepath_prefix}_critic.pth"))
        self.actor_target.load_state_dict(self.actor.state_dict())
        self.critic_target.load_state_dict(self.critic.state_dict())


class RULEnvironment:
    """
    RUL预测环境
    定义状态空间、动作空间和奖励函数
    """
    
    def __init__(self, min_L=30, max_L=100, min_M=50, max_M=200):
        """
        初始化环境
        
        Args:
            min_L (int): 最小窗口长度
            max_L (int): 最大窗口长度
            min_M (int): 最小数据集大小
            max_M (int): 最大数据集大小
        """
        self.min_L = min_L
        self.max_L = max_L
        self.min_M = min_M
        self.max_M = max_M
        
        # 当前参数
        self.current_L = (min_L + max_L) // 2
        self.current_M = (min_M + max_M) // 2
        
        # 历史性能记录
        self.performance_history = []
        
    def get_state(self, mse_loss, aic_value, dtw_similarity, model_complexity=None):
        """
        获取当前状态
        
        Args:
            mse_loss (float): 均方误差
            aic_value (float): AIC值
            dtw_similarity (float): DTW相似度
            model_complexity (float): 模型复杂度（可选）
            
        Returns:
            np.array: 状态向量
        """
        # 归一化状态特征
        normalized_mse = np.clip(mse_loss / 1000, 0, 1)  # 假设MSE最大值为1000
        normalized_aic = np.clip(aic_value / 10000, 0, 1)  # 假设AIC最大值为10000
        normalized_similarity = np.clip(dtw_similarity, 0, 1)
        normalized_L = (self.current_L - self.min_L) / (self.max_L - self.min_L)
        normalized_M = (self.current_M - self.min_M) / (self.max_M - self.min_M)
        
        state = np.array([
            normalized_mse,
            normalized_aic,
            normalized_similarity,
            normalized_L,
            normalized_M
        ])
        
        if model_complexity is not None:
            normalized_complexity = np.clip(model_complexity / 1000000, 0, 1)
            state = np.append(state, normalized_complexity)
        
        return state
    
    def step(self, action):
        """
        执行动作并返回新状态和奖励
        
        Args:
            action (np.array): 动作向量 [delta_L, delta_M]
            
        Returns:
            tuple: (新的L, 新的M, 是否有效)
        """
        # 解析动作
        delta_L, delta_M = action
        
        # 计算新的参数值
        L_range = self.max_L - self.min_L
        M_range = self.max_M - self.min_M
        
        new_L = self.current_L + int(delta_L * L_range * 0.1)  # 10%的调整范围
        new_M = self.current_M + int(delta_M * M_range * 0.1)
        
        # 限制在有效范围内
        new_L = np.clip(new_L, self.min_L, self.max_L)
        new_M = np.clip(new_M, self.min_M, self.max_M)
        
        # 更新当前参数
        self.current_L = new_L
        self.current_M = new_M
        
        return new_L, new_M, True
    
    def compute_reward(self, mse_loss, aic_value, dtw_similarity, 
                      prev_mse=None, prev_aic=None, prev_similarity=None):
        """
        计算奖励函数
        
        Args:
            mse_loss (float): 当前MSE损失
            aic_value (float): 当前AIC值
            dtw_similarity (float): 当前DTW相似度
            prev_mse (float): 前一次MSE损失
            prev_aic (float): 前一次AIC值
            prev_similarity (float): 前一次DTW相似度
            
        Returns:
            float: 奖励值
        """
        # 基础奖励：负的MSE和AIC，正的相似度
        base_reward = -mse_loss * 0.001 - aic_value * 0.0001 + dtw_similarity * 10
        
        # 改进奖励：与前一次性能比较
        improvement_reward = 0
        if prev_mse is not None and prev_aic is not None and prev_similarity is not None:
            mse_improvement = (prev_mse - mse_loss) * 0.01
            aic_improvement = (prev_aic - aic_value) * 0.001
            similarity_improvement = (dtw_similarity - prev_similarity) * 20
            
            improvement_reward = mse_improvement + aic_improvement + similarity_improvement
        
        # 稳定性奖励：避免参数变化过大
        stability_reward = 0
        if len(self.performance_history) > 1:
            recent_performance = self.performance_history[-5:]  # 最近5次性能
            if len(recent_performance) >= 3:
                performance_std = np.std([p['mse'] for p in recent_performance])
                stability_reward = -performance_std * 0.01  # 惩罚不稳定
        
        total_reward = base_reward + improvement_reward + stability_reward
        
        # 记录性能历史
        self.performance_history.append({
            'mse': mse_loss,
            'aic': aic_value,
            'similarity': dtw_similarity,
            'L': self.current_L,
            'M': self.current_M,
            'reward': total_reward
        })
        
        return total_reward
    
    def reset(self):
        """重置环境"""
        self.current_L = (self.min_L + self.max_L) // 2
        self.current_M = (self.min_M + self.max_M) // 2
        self.performance_history = []
        
        return self.current_L, self.current_M
