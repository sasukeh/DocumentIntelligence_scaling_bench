#!/bin/bash
#
# Setup environment variables for Document Intelligence testing
# This script helps configure the .env file interactively.
#

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Get script directory and project root
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
ENV_FILE="$PROJECT_ROOT/.env"
ENV_EXAMPLE="$PROJECT_ROOT/.env.example"

print_header() {
    echo -e "${BLUE}========================================${NC}"
    echo -e "${BLUE}$1${NC}"
    echo -e "${BLUE}========================================${NC}"
}

print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠ $1${NC}"
}

print_error() {
    echo -e "${RED}✗ $1${NC}"
}

# Check if .env already exists
check_existing_env() {
    if [ -f "$ENV_FILE" ]; then
        print_warning ".env file already exists"
        echo ""
        echo "Current contents:"
        echo "----------------------------------------"
        cat "$ENV_FILE" | grep -v "KEY" | head -10
        echo "----------------------------------------"
        echo ""
        echo -e "${YELLOW}Do you want to overwrite it? [y/N]${NC}"
        read -r OVERWRITE
        
        if [[ ! "$OVERWRITE" =~ ^[Yy]$ ]]; then
            echo "Keeping existing .env file."
            exit 0
        fi
    fi
}

# Interactive configuration
configure_env() {
    print_header "Environment Configuration"
    
    echo ""
    echo "You can find these values in the Azure Portal:"
    echo "  1. Go to your Document Intelligence resource"
    echo "  2. Click 'Keys and Endpoint' in the left menu"
    echo ""
    
    # Endpoint
    echo -e "${YELLOW}Enter Document Intelligence Endpoint:${NC}"
    echo "  (e.g., https://your-resource-name.cognitiveservices.azure.com/)"
    read -r DI_ENDPOINT
    
    if [ -z "$DI_ENDPOINT" ]; then
        print_error "Endpoint is required"
        exit 1
    fi
    
    # Ensure endpoint ends with /
    if [[ ! "$DI_ENDPOINT" =~ /$ ]]; then
        DI_ENDPOINT="${DI_ENDPOINT}/"
    fi
    
    # API Key
    echo ""
    echo -e "${YELLOW}Enter Document Intelligence API Key:${NC}"
    echo "  (Key 1 or Key 2 from Azure Portal)"
    read -rs DI_KEY
    echo ""
    
    if [ -z "$DI_KEY" ]; then
        print_error "API Key is required"
        exit 1
    fi
}

# Validate configuration
validate_config() {
    print_header "Validating Configuration"
    
    echo "Testing connection to Document Intelligence..."
    
    # Simple validation - check if endpoint is accessible
    RESPONSE=$(curl -s -o /dev/null -w "%{http_code}" \
        -H "Ocp-Apim-Subscription-Key: $DI_KEY" \
        "${DI_ENDPOINT}documentintelligence/info?api-version=2024-02-29-preview" \
        2>/dev/null || echo "000")
    
    case $RESPONSE in
        200)
            print_success "Connection successful!"
            ;;
        401)
            print_error "Authentication failed - check your API key"
            echo -e "${YELLOW}Continue anyway? [y/N]${NC}"
            read -r CONTINUE
            if [[ ! "$CONTINUE" =~ ^[Yy]$ ]]; then
                exit 1
            fi
            ;;
        404)
            print_warning "Endpoint returned 404 - this might be normal for some API versions"
            ;;
        000)
            print_warning "Could not connect to endpoint - check your network and endpoint URL"
            echo -e "${YELLOW}Continue anyway? [y/N]${NC}"
            read -r CONTINUE
            if [[ ! "$CONTINUE" =~ ^[Yy]$ ]]; then
                exit 1
            fi
            ;;
        *)
            print_warning "Unexpected response code: $RESPONSE"
            ;;
    esac
}

# Create .env file
create_env_file() {
    print_header "Creating .env file"
    
    cat > "$ENV_FILE" << EOF
# Azure Document Intelligence Configuration
# Created by setup_env.sh on $(date)

DI_ENDPOINT=$DI_ENDPOINT
DI_KEY=$DI_KEY

# Optional: Custom model ID (leave empty for prebuilt models)
# DI_MODEL_ID=your-custom-model-id
EOF

    chmod 600 "$ENV_FILE"
    print_success ".env file created at: $ENV_FILE"
    print_success "File permissions set to 600 (owner read/write only)"
}

# Show next steps
show_next_steps() {
    print_header "Setup Complete!"
    
    echo ""
    echo "Your environment is now configured."
    echo ""
    echo "Next steps:"
    echo "  1. Activate virtual environment:"
    echo "     source .venv/bin/activate"
    echo ""
    echo "  2. Run the connection test:"
    echo "     python quick_test.py"
    echo ""
    echo "  3. Run the load test:"
    echo "     python load_test.py --tps 60 --duration 300"
    echo ""
}

# Option: Get config from Azure CLI
get_from_azure_cli() {
    echo -e "${YELLOW}Do you have an existing Document Intelligence resource? [y/N]${NC}"
    read -r HAS_RESOURCE
    
    if [[ "$HAS_RESOURCE" =~ ^[Yy]$ ]]; then
        if command -v az &> /dev/null; then
            echo ""
            echo -e "${YELLOW}Enter the resource name:${NC}"
            read -r RESOURCE_NAME
            
            echo -e "${YELLOW}Enter the resource group:${NC}"
            read -r RESOURCE_GROUP
            
            if [ -n "$RESOURCE_NAME" ] && [ -n "$RESOURCE_GROUP" ]; then
                echo "Fetching configuration from Azure..."
                
                DI_ENDPOINT=$(az cognitiveservices account show \
                    --name "$RESOURCE_NAME" \
                    --resource-group "$RESOURCE_GROUP" \
                    --query "properties.endpoint" \
                    --output tsv 2>/dev/null) || true
                
                DI_KEY=$(az cognitiveservices account keys list \
                    --name "$RESOURCE_NAME" \
                    --resource-group "$RESOURCE_GROUP" \
                    --query "key1" \
                    --output tsv 2>/dev/null) || true
                
                if [ -n "$DI_ENDPOINT" ] && [ -n "$DI_KEY" ]; then
                    print_success "Configuration retrieved from Azure"
                    return 0
                else
                    print_warning "Could not retrieve configuration. Please enter manually."
                fi
            fi
        else
            print_warning "Azure CLI not installed. Please enter configuration manually."
        fi
    fi
    
    return 1
}

# Main
main() {
    print_header "Document Intelligence Environment Setup"
    
    cd "$PROJECT_ROOT"
    
    check_existing_env
    
    # Try to get from Azure CLI first
    if ! get_from_azure_cli; then
        configure_env
    fi
    
    validate_config
    create_env_file
    show_next_steps
}

main "$@"
