#!/bin/bash

# ============================================
# Azure Document Intelligence Resource Cleanup Script
# ============================================
# 
# Usage:
#   bash scripts/cleanup_azure_resources.sh
#   bash scripts/cleanup_azure_resources.sh --resource-group <resource-group-name>
#   bash scripts/cleanup_azure_resources.sh --all  # Delete entire resource group
#
# ============================================

set -e

# Color definitions
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Default values
RESOURCE_GROUP=""
DELETE_RESOURCE_GROUP=false
FORCE=false

# Help message
show_help() {
    echo "Usage: $0 [options]"
    echo ""
    echo "Options:"
    echo "  -g, --resource-group <name>  Specify resource group name"
    echo "  -n, --name <name>            Specify Document Intelligence resource name"
    echo "  --all                        Delete entire resource group"
    echo "  -f, --force                  Delete without confirmation"
    echo "  -h, --help                   Show this help"
    echo ""
    echo "Examples:"
    echo "  $0 -g di-autoscale-test-rg -n di-autoscale-test"
    echo "  $0 -g di-autoscale-test-rg --all"
    echo "  $0 -g di-autoscale-test-rg --all -f"
}

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        -g|--resource-group)
            RESOURCE_GROUP="$2"
            shift 2
            ;;
        -n|--name)
            RESOURCE_NAME="$2"
            shift 2
            ;;
        --all)
            DELETE_RESOURCE_GROUP=true
            shift
            ;;
        -f|--force)
            FORCE=true
            shift
            ;;
        -h|--help)
            show_help
            exit 0
            ;;
        *)
            echo -e "${RED}Unknown option: $1${NC}"
            show_help
            exit 1
            ;;
    esac
done

echo -e "${BLUE}============================================${NC}"
echo -e "${BLUE}Azure Document Intelligence Cleanup${NC}"
echo -e "${BLUE}============================================${NC}"
echo ""

# Check if Azure CLI is installed
if ! command -v az &> /dev/null; then
    echo -e "${RED}Error: Azure CLI is not installed${NC}"
    echo "Install: https://docs.microsoft.com/en-us/cli/azure/install-azure-cli"
    exit 1
fi

# Check login status
echo -e "${YELLOW}Checking Azure login status...${NC}"
if ! az account show &> /dev/null; then
    echo -e "${YELLOW}Please login to Azure${NC}"
    az login
fi

CURRENT_SUBSCRIPTION=$(az account show --query name -o tsv)
echo -e "${GREEN}Current subscription: ${CURRENT_SUBSCRIPTION}${NC}"
echo ""

# Load settings from .env file
if [ -z "$RESOURCE_GROUP" ] && [ -f ".env" ]; then
    echo -e "${YELLOW}Loading settings from .env file...${NC}"le...${NC}"
    
    # Infer resource name from endpoint
    if [ -z "$RESOURCE_NAME" ]; then
        ENDPOINT=$(grep "^DI_ENDPOINT=" .env 2>/dev/null | cut -d'=' -f2 | tr -d '"' | tr -d "'")
        if [ -n "$ENDPOINT" ]; then
            # Extract resource name from https://<resource-name>.cognitiveservices.azure.com/
            RESOURCE_NAME=$(echo "$ENDPOINT" | sed -n 's|https://\([^.]*\)\.cognitiveservices\.azure\.com.*|\1|p')
            echo -e "${GREEN}Inferred resource name from endpoint: ${RESOURCE_NAME}${NC}"
        fi
    fi
fi

# Prompt for resource group if not specified
if [ -z "$RESOURCE_GROUP" ]; then
    echo -e "${YELLOW}Please select a resource group:${NC}"
    echo ""
    
    # Display available resource groups
    echo -e "${BLUE}Available resource groups:${NC}"
    az group list --query "[].{Name:name, Location:location}" -o table
    echo ""
    
    read -p "Enter resource group name: " RESOURCE_GROUP
    
    if [ -z "$RESOURCE_GROUP" ]; then
        echo -e "${RED}Resource group name is required${NC}"
        exit 1
    fi
fi

# Verify resource group exists
if ! az group show --name "$RESOURCE_GROUP" &> /dev/null; then
    echo -e "${RED}Error: Resource group '$RESOURCE_GROUP' not found${NC}"
    exit 1
fi

echo ""
echo -e "${GREEN}Target resource group: ${RESOURCE_GROUP}${NC}"

# Delete entire resource group
if [ "$DELETE_RESOURCE_GROUP" = true ]; then
    echo ""
    echo -e "${RED}Warning: Deleting entire resource group!${NC}"
    echo -e "${RED}This will delete all resources in the resource group.${NC}"
    echo ""
    
    # Display resources in resource group
    echo -e "${YELLOW}Resources in resource group:${NC}"
    az resource list --resource-group "$RESOURCE_GROUP" --query "[].{Name:name, Type:type}" -o table
    echo ""
    
    if [ "$FORCE" != true ]; then
        read -p "Are you sure you want to delete? [y/N]: " CONFIRM
        if [[ ! "$CONFIRM" =~ ^[Yy]$ ]]; then
            echo -e "${YELLOW}Cancelled${NC}"
            exit 0
        fi
    fi
    
    echo ""
    echo -e "${YELLOW}Deleting resource group...${NC}"
    az group delete --name "$RESOURCE_GROUP" --yes --no-wait
    
    echo ""
    echo -e "${GREEN}✓ Started deletion of resource group '$RESOURCE_GROUP'${NC}"
    echo -e "${YELLOW}  Deletion may take several minutes${NC}"
    echo ""
    echo -e "${BLUE}To check deletion status:${NC}"
    echo "  az group show --name $RESOURCE_GROUP"
    
else
    # Delete only Document Intelligence resource
    
    # Search for Cognitive Services in resource group if resource not specified
    if [ -z "$RESOURCE_NAME" ]; then
        echo ""
        echo -e "${YELLOW}Cognitive Services resources in resource group:${NC}"
        RESOURCES=$(az cognitiveservices account list --resource-group "$RESOURCE_GROUP" \
            --query "[].{Name:name, Kind:kind, SKU:sku.name}" -o table)
        
        if [ -z "$RESOURCES" ] || [ "$RESOURCES" = "" ]; then
            echo -e "${YELLOW}No Cognitive Services resources found${NC}"
            exit 0
        fi
        
        echo "$RESOURCES"
        echo ""
        
        # Search for Document Intelligence (FormRecognizer) resources
        DI_RESOURCES=$(az cognitiveservices account list --resource-group "$RESOURCE_GROUP" \
            --query "[?kind=='FormRecognizer'].name" -o tsv)
        
        if [ -z "$DI_RESOURCES" ]; then
            echo -e "${YELLOW}No Document Intelligence resources found${NC}"
            
            read -p "Enter resource name to delete: " RESOURCE_NAME
            if [ -z "$RESOURCE_NAME" ]; then
                echo -e "${RED}Resource name is required${NC}"
                exit 1
            fi
        else
            # Allow selection if multiple resources exist
            RESOURCE_COUNT=$(echo "$DI_RESOURCES" | wc -l | tr -d ' ')
            
            if [ "$RESOURCE_COUNT" -eq 1 ]; then
                RESOURCE_NAME="$DI_RESOURCES"
                echo -e "${GREEN}Document Intelligence resource: ${RESOURCE_NAME}${NC}"
            else
                echo -e "${YELLOW}Multiple Document Intelligence resources found:${NC}"
                echo "$DI_RESOURCES" | nl
                read -p "Select resource number to delete (1-$RESOURCE_COUNT): " SELECTION
                RESOURCE_NAME=$(echo "$DI_RESOURCES" | sed -n "${SELECTION}p")
            fi
        fi
    fi
    
    echo ""
    echo -e "${YELLOW}Target for deletion:${NC}"
    echo -e "  Resource Group: ${RESOURCE_GROUP}"
    echo -e "  Resource Name: ${RESOURCE_NAME}"
    echo ""
    
    if [ "$FORCE" != true ]; then
        read -p "Delete this resource? [y/N]: " CONFIRM
        if [[ ! "$CONFIRM" =~ ^[Yy]$ ]]; then
            echo -e "${YELLOW}Cancelled${NC}"
            exit 0
        fi
    fi
    
    echo ""
    echo -e "${YELLOW}Deleting resource...${NC}"
    
    if az cognitiveservices account delete \
        --name "$RESOURCE_NAME" \
        --resource-group "$RESOURCE_GROUP"; then
        
        echo ""
        echo -e "${GREEN}✓ Resource '$RESOURCE_NAME' deleted${NC}"
        
        # Suggest permanent deletion of soft-deleted resource
        echo ""
        echo -e "${YELLOW}Note: Cognitive Services resources are soft-deleted${NC}"
        echo -e "${YELLOW}To permanently delete, run:${NC}"
        echo ""
        echo "  az cognitiveservices account purge \\"
        echo "    --name $RESOURCE_NAME \\"
        echo "    --resource-group $RESOURCE_GROUP \\"
        echo "    --location <location>"
        
    else
        echo ""
        echo -e "${RED}✗ Failed to delete resource${NC}"
        exit 1
    fi
fi

echo ""
echo -e "${GREEN}============================================${NC}"
echo -e "${GREEN}Cleanup Complete${NC}"
echo -e "${GREEN}============================================${NC}"

# Suggest .env file cleanup
if [ -f ".env" ]; then
    echo ""
    echo -e "${YELLOW}Do you also want to delete the .env file?${NC}"
    if [ "$FORCE" != true ]; then
        read -p "[y/N]: " CONFIRM_ENV
        if [[ "$CONFIRM_ENV" =~ ^[Yy]$ ]]; then
            rm .env
            echo -e "${GREEN}✓ .env file deleted${NC}"
        fi
    fi
fi
