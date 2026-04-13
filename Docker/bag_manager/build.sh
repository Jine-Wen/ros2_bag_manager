#!/bin/bash
# Build and push Docker image for Bag Manager

set -e

IMAGE_NAME="jetseaai/bag-manager"
VERSION="1.0.0"
REGISTRY="docker.io"

echo "🔨 Building Docker image: $REGISTRY/$IMAGE_NAME:$VERSION"

cd "$(dirname "$0")"

docker build \
    -t "$REGISTRY/$IMAGE_NAME:$VERSION" \
    -t "$REGISTRY/$IMAGE_NAME:latest" \
    -f bag_manager/Dockerfile \
    ../../

echo "✅ Build complete!"
echo ""
echo "To push the image, run:"
echo "  docker push $REGISTRY/$IMAGE_NAME:$VERSION"
echo "  docker push $REGISTRY/$IMAGE_NAME:latest"
echo ""
echo "To run with docker-compose:"
echo "  cd ../../"
echo "  docker-compose -f Docker/bag_manager/docker-compose.yml up"
