const EvidenceStorage = artifacts.require("EvidenceStorage");

module.exports = async function(deployer, network, accounts) {
    console.log(`Deploying to network: ${network}`);
    console.log(`Deployer account: ${accounts[0]}`);
    
    try {
        // Deploy EvidenceStorage contract
        console.log("Deploying EvidenceStorage contract...");
        await deployer.deploy(EvidenceStorage);
        
        const evidenceStorage = await EvidenceStorage.deployed();
        console.log(`EvidenceStorage deployed at: ${evidenceStorage.address}`);
        
        // Grant initial roles
        console.log("Setting up initial roles...");
        
        const INVESTIGATOR_ROLE = await evidenceStorage.INVESTIGATOR_ROLE();
        const ADMIN_ROLE = await evidenceStorage.ADMIN_ROLE();
        const LEGAL_AUTHORITY_ROLE = await evidenceStorage.LEGAL_AUTHORITY_ROLE();
        
        // Grant roles to deployer
        await evidenceStorage.grantRole(INVESTIGATOR_ROLE, accounts[0]);
        await evidenceStorage.grantRole(ADMIN_ROLE, accounts[0]);
        await evidenceStorage.grantRole(LEGAL_AUTHORITY_ROLE, accounts[0]);
        
        console.log(`Granted roles to deployer (${accounts[0]}):`);
        console.log(`- INVESTIGATOR_ROLE: ${INVESTIGATOR_ROLE}`);
        console.log(`- ADMIN_ROLE: ${ADMIN_ROLE}`);
        console.log(`- LEGAL_AUTHORITY_ROLE: ${LEGAL_AUTHORITY_ROLE}`);
        
        // Grant roles to additional accounts if available
        if (accounts.length > 1) {
            await evidenceStorage.grantRole(INVESTIGATOR_ROLE, accounts[1]);
            console.log(`Granted INVESTIGATOR_ROLE to: ${accounts[1]}`);
        }
        
        if (accounts.length > 2) {
            await evidenceStorage.grantRole(LEGAL_AUTHORITY_ROLE, accounts[2]);
            console.log(`Granted LEGAL_AUTHORITY_ROLE to: ${accounts[2]}`);
        }
        
        console.log("Deployment completed successfully!");
        console.log("Contract addresses:");
        console.log(`- EvidenceStorage: ${evidenceStorage.address}`);
        
        // Save deployment info
        const fs = require('fs');
        const path = require('path');
        const deploymentPath = path.join(__dirname, '..', 'deployment.json');
        fs.writeFileSync(deploymentPath, JSON.stringify(deploymentInfo, null, 2));
        console.log(`Deployment info saved to: ${deploymentPath}`);
        
    } catch (error) {
        console.error("Deployment failed:", error);
        throw error;
    }
}; 