#!/bin/bash

# Script to install NVIDIA Container Toolkit for Ollama GPU support
# Run this script with: bash install-gpu-support.sh

echo "Installing NVIDIA Container Toolkit for Docker GPU support..."
echo ""

# Install nvidia-container-toolkit from Arch repos
echo "Step 1: Installing nvidia-container-toolkit..."
sudo pacman -S --needed nvidia-container-toolkit

# Configure Docker to use NVIDIA runtime
echo ""
echo "Step 2: Configuring Docker runtime..."
sudo nvidia-ctk runtime configure --runtime=docker

# Restart Docker to apply changes
echo ""
echo "Step 3: Restarting Docker service..."
sudo systemctl restart docker

# Verify GPU is accessible
echo ""
echo "Step 4: Testing GPU access..."
docker run --rm --gpus all nvidia/cuda:12.0.0-base-ubuntu22.04 nvidia-smi

echo ""
echo "✅ GPU support installed successfully!"
echo ""
echo "Now you can start Ollama with GPU:"
echo "  cd /home/dmitryschab/Documents/projects/insightai"
echo "  docker-compose down ollama"
echo "  # Update docker-compose.yml to uncomment GPU settings"
echo "  docker-compose up -d ollama"
