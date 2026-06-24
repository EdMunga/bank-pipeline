# Start from the official Node.js image (slim = smaller file size)
FROM node:20-alpine

# Set the working directory inside the container
WORKDIR /app

# Copy package files first (Docker caches this layer — speeds up rebuilds)
COPY package.json .

# Install dependencies
RUN npm install

# Copy the rest of the source code
COPY . .

# Tell Docker this container listens on port 3000
EXPOSE 3000

# The command that runs when the container starts
CMD ["node", "src/index.js"]