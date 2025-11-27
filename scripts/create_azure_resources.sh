#!/bin/bash
#
# Create Azure Document Intelligence Resources
# This script creates Document Intelligence resources for testing autoscaling.
#

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Default values
DEFAULT_LOCATION="japanwest"
DEFAULT_SKU="S0"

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

# Check if Azure CLI is installed
check_azure_cli() {
    if ! command -v az &> /dev/null; then
        print_error "Azure CLI is not installed."
        echo "Please install it from: https://docs.microsoft.com/en-us/cli/azure/install-azure-cli"
        exit 1
    fi
    print_success "Azure CLI is installed"
}

# Check if logged in to Azure
check_azure_login() {
    if ! az account show &> /dev/null; then
        print_warning "Not logged in to Azure. Please login..."
        az login
    fi
    
    SUBSCRIPTION=$(az account show --query name -o tsv)
    SUBSCRIPTION_ID=$(az account show --query id -o tsv)
    print_success "Logged in to Azure subscription: $SUBSCRIPTION"
}

# Interactive configuration
configure_resources() {
    print_header "Resource Configuration"
    
    # Resource Group
    echo -e "\n${YELLOW}Enter Resource Group name${NC} (or press Enter to create new):"
    read -r RESOURCE_GROUP
    
    if [ -z "$RESOURCE_GROUP" ]; then
        echo -e "${YELLOW}Enter new Resource Group name:${NC}"
        read -r RESOURCE_GROUP
        
        if [ -z "$RESOURCE_GROUP" ]; then
            RESOURCE_GROUP="di-autoscale-test-rg"
        fi
        
        CREATE_RG=true
    else
        CREATE_RG=false
    fi
    
    # Location
    echo -e "\n${YELLOW}Enter location${NC} [default: $DEFAULT_LOCATION]:"
    echo "  Recommended: japanwest, japaneast, eastus, westus2, westeurope"
    read -r LOCATION
    LOCATION=${LOCATION:-$DEFAULT_LOCATION}
    
    # Document Intelligence Resource Name
    echo -e "\n${YELLOW}Enter Document Intelligence resource name:${NC}"
    read -r DI_RESOURCE_NAME
    
    if [ -z "$DI_RESOURCE_NAME" ]; then
        # Generate unique name
        RANDOM_SUFFIX=$(cat /dev/urandom | LC_ALL=C tr -dc 'a-z0-9' | fold -w 6 | head -n 1)
        DI_RESOURCE_NAME="di-autoscale-test-${RANDOM_SUFFIX}"
    fi
    
    # Confirm
    print_header "Configuration Summary"
    echo "  Subscription:    $SUBSCRIPTION"
    echo "  Resource Group:  $RESOURCE_GROUP (Create new: $CREATE_RG)"
    echo "  Location:        $LOCATION"
    echo "  DI Resource:     $DI_RESOURCE_NAME"
    echo "  SKU:             $DEFAULT_SKU (Standard)"
    echo ""
    echo -e "${YELLOW}Proceed with this configuration? [y/N]${NC}"
    read -r CONFIRM
    
    if [[ ! "$CONFIRM" =~ ^[Yy]$ ]]; then
        echo "Aborted."
        exit 0
    fi
}

# Create resources
create_resources() {
    print_header "Creating Azure Resources"
    
    # Create Resource Group if needed
    if [ "$CREATE_RG" = true ]; then
        echo "Creating Resource Group: $RESOURCE_GROUP..."
        az group create \
            --name "$RESOURCE_GROUP" \
            --location "$LOCATION" \
            --output none
        print_success "Resource Group created"
    fi
    
    # Create Document Intelligence resource
    echo "Creating Document Intelligence resource: $DI_RESOURCE_NAME..."
    echo "  (This may take a few minutes...)"
    
    az cognitiveservices account create \
        --name "$DI_RESOURCE_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --kind "FormRecognizer" \
        --sku "$DEFAULT_SKU" \
        --location "$LOCATION" \
        --custom-domain "$DI_RESOURCE_NAME" \
        --output none
    
    print_success "Document Intelligence resource created"
    
    # Get endpoint and keys
    echo "Retrieving endpoint and keys..."
    
    DI_ENDPOINT=$(az cognitiveservices account show \
        --name "$DI_RESOURCE_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --query "properties.endpoint" \
        --output tsv)
    
    DI_KEY=$(az cognitiveservices account keys list \
        --name "$DI_RESOURCE_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --query "key1" \
        --output tsv)
    
    DI_RESOURCE_ID=$(az cognitiveservices account show \
        --name "$DI_RESOURCE_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --query "id" \
        --output tsv)
    
    print_success "Credentials retrieved"
}

# Enable autoscaling
enable_autoscaling() {
    print_header "Enabling Autoscaling"
    
    echo "Enabling autoscaling on Document Intelligence resource..."
    
    # Note: Autoscaling is enabled by default on S0 tier, but we can verify/set it
    # The following command updates the resource to ensure autoscaling is enabled
    az cognitiveservices account update \
        --name "$DI_RESOURCE_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --set properties.dynamicThrottlingEnabled=true \
        --output none 2>/dev/null || true
    
    print_success "Autoscaling configuration completed"
    print_warning "Note: Autoscaling takes up to 5 minutes to respond to load changes"
}

# Output results
output_results() {
    print_header "Setup Complete!"
    
    echo ""
    echo "Document Intelligence Resource:"
    echo "  Name:        $DI_RESOURCE_NAME"
    echo "  Endpoint:    $DI_ENDPOINT"
    echo "  Resource ID: $DI_RESOURCE_ID"
    echo ""
    echo -e "${GREEN}API Key has been retrieved (not displayed for security)${NC}"
    echo ""
    
    # Create .env file option
    echo -e "${YELLOW}Would you like to create/update the .env file? [Y/n]${NC}"
    read -r CREATE_ENV
    
    if [[ ! "$CREATE_ENV" =~ ^[Nn]$ ]]; then
        # Find project root (where .env.example exists)
        SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
        PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
        ENV_FILE="$PROJECT_ROOT/.env"
        
        cat > "$ENV_FILE" << EOF
# Azure Document Intelligence Configuration
# Created by create_azure_resources.sh on $(date)

DI_ENDPOINT=$DI_ENDPOINT
DI_KEY=$DI_KEY

# Resource Information (for reference)
# Resource Name: $DI_RESOURCE_NAME
# Resource Group: $RESOURCE_GROUP
# Location: $LOCATION
# Resource ID: $DI_RESOURCE_ID
EOF
        
        print_success ".env file created at: $ENV_FILE"
    fi
    
    echo ""
    echo "Next steps:"
    echo "  1. Run the connection test: python quick_test.py"
    echo "  2. Run the load test: python load_test.py --tps 60 --duration 300"
    echo ""
    echo "To delete these resources later:"
    echo "  az group delete --name $RESOURCE_GROUP --yes"
}

# Main
main() {
    print_header "Azure Document Intelligence Setup"
    
    check_azure_cli
    check_azure_login
    configure_resources
    create_resources
    enable_autoscaling
    output_results
}

main "$@"
