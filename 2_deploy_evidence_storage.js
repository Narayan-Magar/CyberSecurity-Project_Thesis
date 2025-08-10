const EvidenceStorage = artifacts.require("EvidenceStorage");

module.exports = async function (deployer, network, accounts) {
  console.log("Deploying EvidenceStorage contract...");
  console.log("Network:", network);
  console.log("Deployer account:", accounts[0]);
  
  try {
    // Deploy the EvidenceStorage contract
    await deployer.deploy(EvidenceStorage);
    
    const evidenceStorage = await EvidenceStorage.deployed();
    console.log("EvidenceStorage deployed at:", evidenceStorage.address);
    
    // Set up initial roles for development
    if (network === "development" || network === "ganache") {
      console.log("Setting up initial roles for development...");
      
      // Grant roles to multiple accounts for testing
      const INVESTIGATOR_ROLE = await evidenceStorage.INVESTIGATOR_ROLE();
      const ADMIN_ROLE = await evidenceStorage.ADMIN_ROLE();
      const LEGAL_AUTHORITY_ROLE = await evidenceStorage.LEGAL_AUTHORITY_ROLE();
      
      // Grant roles to additional accounts if available
      if (accounts.length > 1) {
        await evidenceStorage.grantRole(INVESTIGATOR_ROLE, accounts[1]);
        console.log("Granted INVESTIGATOR_ROLE to:", accounts[1]);
      }
      
      if (accounts.length > 2) {
        await evidenceStorage.grantRole(LEGAL_AUTHORITY_ROLE, accounts[2]);
        console.log("Granted LEGAL_AUTHORITY_ROLE to:", accounts[2]);
      }
      
      console.log("Initial setup completed successfully!");
    }
    
    // Save deployment info
    const fs = require('fs');
    let blockNumber = 'unknown';
    
    try {
      const receipt = await web3.eth.getTransactionReceipt(evidenceStorage.transactionHash);
      if (receipt && receipt.blockNumber) {
        blockNumber = receipt.blockNumber;
      }
    } catch (error) {
      console.log("Warning: Could not get block number:", error.message);
    }
    
    const deploymentInfo = {
      contractAddress: evidenceStorage.address,
      network: network,
      deployedAt: new Date().toISOString(),
      deployer: accounts[0],
      blockNumber: blockNumber,
      transactionHash: evidenceStorage.transactionHash
    };
    
    fs.writeFileSync(
      'deployment-info.json',
      JSON.stringify(deploymentInfo, null, 2)
    );
    
    console.log("Deployment info saved to deployment-info.json");
    
  } catch (error) {
    console.error("Deployment failed:", error);
    throw error;
  }
}; 