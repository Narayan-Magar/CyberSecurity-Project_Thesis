// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

import "@openzeppelin/contracts/access/AccessControl.sol";
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";
import "@openzeppelin/contracts/utils/Strings.sol";

/**
 * @title EvidenceStorage
 * @dev Blockchain-based secure digital evidence storage system
 * Designed for cybercrime investigation in Kathmandu Valley
 */
contract EvidenceStorage is AccessControl, ReentrancyGuard {
    using Strings for uint256;
    
    // Role definitions
    bytes32 public constant INVESTIGATOR_ROLE = keccak256("INVESTIGATOR_ROLE");
    bytes32 public constant ADMIN_ROLE = keccak256("ADMIN_ROLE");
    bytes32 public constant LEGAL_AUTHORITY_ROLE = keccak256("LEGAL_AUTHORITY_ROLE");
    
    // Evidence structure
    struct Evidence {
        string evidenceHash;           // SHA-256 hash of evidence file
        string metadata;               // JSON metadata (case number, description, etc.)
        address uploadedBy;            // Address of uploader
        uint256 timestamp;             // Upload timestamp
        string caseNumber;             // Kathmandu Valley case number
        string location;               // Crime scene location
        string evidenceType;           // Type of evidence (digital, physical, etc.)
        bool isVerified;               // Verification status
        address verifiedBy;            // Address of verifier
        uint256 verificationTimestamp; // Verification timestamp
        string chainOfCustody;         // Chain of custody tracking
    }
    
    // Attack detection structure
    struct SecurityEvent {
        string eventType;              // Type of security event
        string description;            // Event description
        address detectedBy;            // Address that detected the event
        uint256 timestamp;             // Detection timestamp
        string severity;               // Severity level (LOW, MEDIUM, HIGH, CRITICAL)
        bool isResolved;               // Resolution status
    }
    
    // Audit log structure for comprehensive tracking
    struct AuditLog {
        uint256 logId;                 // Unique log identifier
        string action;                 // Action performed (UPLOAD, VERIFY, ACCESS, MODIFY, DELETE)
        address performedBy;           // Address of user who performed action
        uint256 timestamp;             // Timestamp of action
        string details;                // Detailed description of action
        bytes32 evidenceId;            // Related evidence ID (if applicable)
        string userAgent;              // User agent/client information
        string ipAddress;              // IP address of user
        string sessionId;              // Session identifier
        bool success;                  // Whether action was successful
        string errorMessage;           // Error message if failed
    }
    
    // State variables
    mapping(bytes32 => Evidence) public evidenceRegistry;
    mapping(uint256 => SecurityEvent) public securityEvents;
    mapping(address => uint256[]) public userEvidence;
    mapping(string => bytes32) public caseEvidence;
    
    // Audit logging
    mapping(uint256 => AuditLog) public auditLogs;
    mapping(address => uint256[]) public userAuditLogs;
    mapping(bytes32 => uint256[]) public evidenceAuditLogs;
    
    uint256 public evidenceCount;
    uint256 public securityEventCount;
    uint256 public auditLogCount;
    
    // Events
    event EvidenceUploaded(
        bytes32 indexed evidenceId,
        string evidenceHash,
        address indexed uploadedBy,
        string caseNumber,
        uint256 timestamp
    );
    
    event EvidenceVerified(
        bytes32 indexed evidenceId,
        address indexed verifiedBy,
        uint256 timestamp
    );
    
    event SecurityEventDetected(
        uint256 indexed eventId,
        string eventType,
        string severity,
        address indexed detectedBy,
        uint256 timestamp
    );
    
    event AccessAttempt(
        address indexed user,
        bytes32 indexed evidenceId,
        bool success,
        uint256 timestamp
    );
    
    event AuditLogCreated(
        uint256 indexed logId,
        string action,
        address indexed performedBy,
        uint256 timestamp,
        bool success
    );
    
    // Modifiers
    modifier onlyAuthorized() {
        require(
            hasRole(INVESTIGATOR_ROLE, msg.sender) ||
            hasRole(ADMIN_ROLE, msg.sender) ||
            hasRole(LEGAL_AUTHORITY_ROLE, msg.sender),
            "EvidenceStorage: Unauthorized access"
        );
        _;
    }
    
    modifier evidenceExists(bytes32 evidenceId) {
        require(
            bytes(evidenceRegistry[evidenceId].evidenceHash).length > 0,
            "EvidenceStorage: Evidence does not exist"
        );
        _;
    }
    
    constructor() {
        _grantRole(DEFAULT_ADMIN_ROLE, msg.sender);
        _grantRole(ADMIN_ROLE, msg.sender);
        _grantRole(INVESTIGATOR_ROLE, msg.sender);
        _grantRole(LEGAL_AUTHORITY_ROLE, msg.sender);
    }
    
    /**
     * @dev Upload new evidence to the blockchain
     * @param evidenceHash SHA-256 hash of the evidence file
     * @param metadata JSON metadata string
     * @param caseNumber Kathmandu Valley case number
     * @param location Crime scene location
     * @param evidenceType Type of evidence
     */
    function uploadEvidence(
        string memory evidenceHash,
        string memory metadata,
        string memory caseNumber,
        string memory location,
        string memory evidenceType
    ) external onlyAuthorized nonReentrant returns (bytes32) {
        require(bytes(evidenceHash).length > 0, "EvidenceStorage: Invalid evidence hash");
        require(bytes(caseNumber).length > 0, "EvidenceStorage: Case number required");
        
        bytes32 evidenceId = keccak256(abi.encodePacked(
            evidenceHash,
            msg.sender,
            block.timestamp,
            evidenceCount
        ));
        
        Evidence memory newEvidence = Evidence({
            evidenceHash: evidenceHash,
            metadata: metadata,
            uploadedBy: msg.sender,
            timestamp: block.timestamp,
            caseNumber: caseNumber,
            location: location,
            evidenceType: evidenceType,
            isVerified: false,
            verifiedBy: address(0),
            verificationTimestamp: 0,
            chainOfCustody: string(abi.encodePacked(
                "Created by: ", _addressToString(msg.sender),
                " at: ", block.timestamp.toString()
            ))
        });
        
        evidenceRegistry[evidenceId] = newEvidence;
        userEvidence[msg.sender].push(evidenceCount);
        caseEvidence[caseNumber] = evidenceId;
        evidenceCount++;
        
        emit EvidenceUploaded(evidenceId, evidenceHash, msg.sender, caseNumber, block.timestamp);
        
        return evidenceId;
    }
    
    /**
     * @dev Verify evidence by authorized personnel
     * @param evidenceId ID of the evidence to verify
     * @param verificationNotes Additional verification notes
     */
    function verifyEvidence(
        bytes32 evidenceId,
        string memory verificationNotes
    ) external onlyAuthorized evidenceExists(evidenceId) nonReentrant {
        require(
            hasRole(ADMIN_ROLE, msg.sender) || hasRole(LEGAL_AUTHORITY_ROLE, msg.sender),
            "EvidenceStorage: Only admins and legal authorities can verify evidence"
        );
        
        Evidence storage evidence = evidenceRegistry[evidenceId];
        require(!evidence.isVerified, "EvidenceStorage: Evidence already verified");
        
        evidence.isVerified = true;
        evidence.verifiedBy = msg.sender;
        evidence.verificationTimestamp = block.timestamp;
        evidence.chainOfCustody = string(abi.encodePacked(
            evidence.chainOfCustody,
            " | Verified by: ", _addressToString(msg.sender),
            " at: ", block.timestamp.toString(),
            " | Notes: ", verificationNotes
        ));
        
        emit EvidenceVerified(evidenceId, msg.sender, block.timestamp);
    }
    
    /**
     * @dev Get evidence details
     * @param evidenceId ID of the evidence
     */
    function getEvidence(bytes32 evidenceId) external view evidenceExists(evidenceId) returns (
        string memory evidenceHash,
        string memory metadata,
        address uploadedBy,
        uint256 timestamp,
        string memory caseNumber,
        string memory location,
        string memory evidenceType,
        bool isVerified,
        address verifiedBy,
        uint256 verificationTimestamp,
        string memory chainOfCustody
    ) {
        Evidence memory evidence = evidenceRegistry[evidenceId];
        return (
            evidence.evidenceHash,
            evidence.metadata,
            evidence.uploadedBy,
            evidence.timestamp,
            evidence.caseNumber,
            evidence.location,
            evidence.evidenceType,
            evidence.isVerified,
            evidence.verifiedBy,
            evidence.verificationTimestamp,
            evidence.chainOfCustody
        );
    }
    
    /**
     * @dev Record security event for attack detection
     * @param eventType Type of security event
     * @param description Event description
     * @param severity Severity level
     */
    function recordSecurityEvent(
        string memory eventType,
        string memory description,
        string memory severity
    ) external onlyAuthorized {
        SecurityEvent memory newEvent = SecurityEvent({
            eventType: eventType,
            description: description,
            detectedBy: msg.sender,
            timestamp: block.timestamp,
            severity: severity,
            isResolved: false
        });
        
        securityEvents[securityEventCount] = newEvent;
        securityEventCount++;
        
        emit SecurityEventDetected(
            securityEventCount - 1,
            eventType,
            severity,
            msg.sender,
            block.timestamp
        );
    }
    
    /**
     * @dev Get security event details
     * @param eventId ID of the security event
     */
    function getSecurityEvent(uint256 eventId) external view returns (
        string memory eventType,
        string memory description,
        address detectedBy,
        uint256 timestamp,
        string memory severity,
        bool isResolved
    ) {
        require(eventId < securityEventCount, "EvidenceStorage: Event does not exist");
        SecurityEvent memory event_ = securityEvents[eventId];
        return (
            event_.eventType,
            event_.description,
            event_.detectedBy,
            event_.timestamp,
            event_.severity,
            event_.isResolved
        );
    }
    
    /**
     * @dev Get evidence by case number
     * @param caseNumber Kathmandu Valley case number
     */
    function getEvidenceByCase(string memory caseNumber) external view returns (bytes32) {
        return caseEvidence[caseNumber];
    }
    
    /**
     * @dev Get user's evidence list
     * @param user Address of the user
     */
    function getUserEvidence(address user) external view returns (uint256[] memory) {
        return userEvidence[user];
    }
    
    /**
     * @dev Grant role to address
     * @param role Role to grant
     * @param account Address to grant role to
     */
    function grantRole(bytes32 role, address account) public override onlyRole(getRoleAdmin(role)) {
        super.grantRole(role, account);
    }
    
    /**
     * @dev Revoke role from address
     * @param role Role to revoke
     * @param account Address to revoke role from
     */
    function revokeRole(bytes32 role, address account) public override onlyRole(getRoleAdmin(role)) {
        super.revokeRole(role, account);
    }
    
    /**
     * @dev Create audit log entry
     * @param action Action performed
     * @param details Detailed description
     * @param evidenceId Related evidence ID
     * @param userAgent User agent information
     * @param ipAddress IP address
     * @param sessionId Session identifier
     * @param success Whether action was successful
     * @param errorMessage Error message if failed
     */
    function _createAuditLog(
        string memory action,
        string memory details,
        bytes32 evidenceId,
        string memory userAgent,
        string memory ipAddress,
        string memory sessionId,
        bool success,
        string memory errorMessage
    ) internal {
        AuditLog memory newLog = AuditLog({
            logId: auditLogCount,
            action: action,
            performedBy: msg.sender,
            timestamp: block.timestamp,
            details: details,
            evidenceId: evidenceId,
            userAgent: userAgent,
            ipAddress: ipAddress,
            sessionId: sessionId,
            success: success,
            errorMessage: errorMessage
        });
        
        auditLogs[auditLogCount] = newLog;
        userAuditLogs[msg.sender].push(auditLogCount);
        
        if (evidenceId != bytes32(0)) {
            evidenceAuditLogs[evidenceId].push(auditLogCount);
        }
        
        auditLogCount++;
        
        emit AuditLogCreated(
            newLog.logId,
            action,
            msg.sender,
            block.timestamp,
            success
        );
    }
    
    /**
     * @dev Get audit log by ID
     * @param logId ID of the audit log
     */
    function getAuditLog(uint256 logId) external view returns (
        uint256 logId_,
        string memory action,
        address performedBy,
        uint256 timestamp,
        string memory details,
        bytes32 evidenceId,
        string memory userAgent,
        string memory ipAddress,
        string memory sessionId,
        bool success,
        string memory errorMessage
    ) {
        require(logId < auditLogCount, "EvidenceStorage: Audit log does not exist");
        AuditLog memory log = auditLogs[logId];
        return (
            log.logId,
            log.action,
            log.performedBy,
            log.timestamp,
            log.details,
            log.evidenceId,
            log.userAgent,
            log.ipAddress,
            log.sessionId,
            log.success,
            log.errorMessage
        );
    }
    
    /**
     * @dev Get audit logs for a specific user
     * @param user Address of the user
     */
    function getUserAuditLogs(address user) external view returns (uint256[] memory) {
        return userAuditLogs[user];
    }
    
    /**
     * @dev Get audit logs for a specific evidence
     * @param evidenceId ID of the evidence
     */
    function getEvidenceAuditLogs(bytes32 evidenceId) external view returns (uint256[] memory) {
        return evidenceAuditLogs[evidenceId];
    }
    
    /**
     * @dev Get total audit log count
     */
    function getAuditLogCount() external view returns (uint256) {
        return auditLogCount;
    }
    
    /**
     * @dev Helper function to convert address to string
     */
    function _addressToString(address addr) internal pure returns (string memory) {
        return Strings.toHexString(uint160(addr), 20);
    }
    
    /**
     * @dev Get total evidence count
     */
    function getEvidenceCount() external view returns (uint256) {
        return evidenceCount;
    }
    
    /**
     * @dev Get total security events count
     */
    function getSecurityEventCount() external view returns (uint256) {
        return securityEventCount;
    }
} 