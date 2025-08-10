// Blockchain Evidence Storage System - Frontend JavaScript
// Now with complete authentication, user registration, and case management

class EvidenceStorageApp {
    constructor() {
        this.currentUser = null;
        this.userPermissions = [];
        this.currentCases = [];
        this.socket = null;
        this.auditMonitoringActive = false;
        this.realTimeStats = {};
        this.init();
    }

    // Utility function to get authentication token from any storage location
    getAuthToken() {
        return localStorage.getItem('token') || localStorage.getItem('auth_token') || 
               sessionStorage.getItem('token') || sessionStorage.getItem('auth_token');
    }

    async init() {
        // Check if user is logged in
        const token = this.getAuthToken();
        if (token) {
            await this.loadUserProfile();
        }
        
        if (!this.currentUser) {
            this.redirectToLogin();
            return;
        }
        
        this.setupEventListeners();
        this.setupUI();
        this.initializeWebSocket();
        await this.loadInitialData();
        this.startPeriodicUpdates();
    }

    async loadUserProfile() {
        try {
            const token = this.getAuthToken();
            console.log('Loading user profile with token:', token ? 'Token found' : 'No token');
            
            const response = await fetch('/api/auth/profile', {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });

            console.log('Profile response:', response.status);
            
            if (response.ok) {
                const data = await response.json();
                console.log('User profile loaded:', data);
                this.currentUser = data.user;
                this.userPermissions = data.permissions;
                this.updateUserInterface();
            } else {
                console.log('Profile loading failed - redirecting to login');
                this.logout();
            }
        } catch (error) {
            console.error('Failed to load user profile:', error);
            this.logout();
        }
    }

    updateUserInterface() {
        if (!this.currentUser) return;

        // Get user display name - handle different user object formats
        const userDisplayName = this.currentUser.full_name || this.currentUser.name || this.currentUser.username || 'User';
        const userInitials = userDisplayName.charAt(0).toUpperCase();
        const userRole = this.currentUser.role || 'User';
        const userEmail = this.currentUser.email || '';
        const userDepartment = this.currentUser.department || '';

        // Update user info in header
        const userInfo = document.getElementById('user-info');
        if (userInfo) {
            // Update avatar and basic info
            const userAvatar = document.getElementById('user-avatar');
            const userName = document.getElementById('user-name');
            const userRoleElement = document.getElementById('user-role');
            
            if (userAvatar) {
                userAvatar.innerHTML = userInitials;
            }
            if (userName) {
                userName.textContent = userDisplayName;
            }
            if (userRoleElement) {
                userRoleElement.textContent = userRole;
            }
        }

        // Show/hide tabs based on permissions
        this.updateTabVisibility();
    }

    updateTabVisibility() {
        const tabs = {
            'upload-tab': 'upload_evidence',
            'cases-tab': 'view_own_cases',
            'audit-tab': 'view_audit_logs',
            'security-tab': 'view_security_events',
            'analytics-tab': 'view_analytics',
            'admin-tab': 'manage_users'
        };

        Object.entries(tabs).forEach(([tabId, permission]) => {
            const tabElement = document.getElementById(tabId);
            if (tabElement) {
                const hasPermission = this.userPermissions.some(p => p.id === permission);
                tabElement.style.display = hasPermission ? 'block' : 'none';
            }
        });
    }

    toggleUserDropdown() {
        const dropdown = document.getElementById('user-dropdown-menu');
        if (dropdown) {
            dropdown.style.display = dropdown.style.display === 'block' ? 'none' : 'block';
        }
    }

    redirectToLogin() {
        window.location.href = 'login.html';
    }

    async logout() {
        try {
            const token = this.getAuthToken();
            if (token) {
                await fetch('/api/auth/logout', {
                    method: 'POST',
                    headers: {
                        'Authorization': `Bearer ${token}`
                    }
                });
            }
        } catch (error) {
            console.error('Logout error:', error);
        } finally {
            // Clear all possible token storage locations
            localStorage.removeItem('token');
            localStorage.removeItem('auth_token');
            localStorage.removeItem('user');
            sessionStorage.removeItem('token');
            sessionStorage.removeItem('auth_token');
            sessionStorage.removeItem('user');
            this.currentUser = null;
            this.userPermissions = [];
            this.redirectToLogin();
        }
    }

    setupEventListeners() {
        // Tab switching (handle both old and new class names)
        document.querySelectorAll('.tab-button, .nav-btn').forEach(button => {
            button.addEventListener('click', (e) => {
                const tabId = e.target.dataset.tab || e.target.closest('[data-tab]')?.dataset.tab;
                if (tabId) {
                    this.switchTab(tabId);
                }
            });
        });

        // Upload form
        const uploadForm = document.getElementById('upload-form');
        if (uploadForm) {
            uploadForm.addEventListener('submit', (e) => this.handleUpload(e));
        }

        // Add logout functionality to user info
        const userInfo = document.getElementById('user-info');
        if (userInfo) {
            userInfo.addEventListener('click', (e) => {
                // Create simple logout menu on click
                if (confirm('Do you want to logout?')) {
                    this.logout();
                }
            });
            userInfo.style.cursor = 'pointer';
            userInfo.title = 'Click to logout';
        }

        // Close dropdown when clicking outside
        document.addEventListener('click', (e) => {
            if (!e.target.closest('.user-dropdown')) {
                const dropdown = document.getElementById('user-dropdown-menu');
                if (dropdown) {
                    dropdown.style.display = 'none';
                }
            }
        });
    }

    setupUI() {
        // Add case creation modal
        this.createCaseModal();
        
        // Set up file upload drag and drop
        this.setupFileUpload();
        
        // Fix dropdown styling issues
        this.fixDropdownStyling();
    }

    setupFileUpload() {
        const fileUploadArea = document.getElementById('file-upload-area');
        const fileInput = document.getElementById('evidence-file');
        
        if (fileUploadArea && fileInput) {
            fileUploadArea.addEventListener('click', () => {
                fileInput.click();
            });
            
            fileUploadArea.addEventListener('dragover', (e) => {
                e.preventDefault();
                fileUploadArea.classList.add('drag-over');
            });
            
            fileUploadArea.addEventListener('dragleave', () => {
                fileUploadArea.classList.remove('drag-over');
            });
            
            fileUploadArea.addEventListener('drop', (e) => {
                e.preventDefault();
                fileUploadArea.classList.remove('drag-over');
                const files = e.dataTransfer.files;
                if (files.length > 0) {
                    fileInput.files = files;
                    this.updateFileUploadDisplay(files[0]);
                }
            });
            
            fileInput.addEventListener('change', (e) => {
                if (e.target.files.length > 0) {
                    this.updateFileUploadDisplay(e.target.files[0]);
                }
            });
        }
    }

    updateFileUploadDisplay(file) {
        const fileUploadArea = document.getElementById('file-upload-area');
        const uploadText = fileUploadArea.querySelector('.upload-text');
        const uploadSubtext = fileUploadArea.querySelector('.upload-subtext');
        
        if (uploadText) {
            uploadText.textContent = file ? file.name : 'Drop files here or click to browse';
        }
        if (uploadSubtext) {
            uploadSubtext.textContent = file ? `Size: ${this.formatFileSize(file.size)}` : 'Maximum file size: 100MB';
        }
    }

    fixDropdownStyling() {
        // Fix evidence type dropdown styling
        const evidenceTypeSelect = document.getElementById('evidence-type');
        if (evidenceTypeSelect) {
            evidenceTypeSelect.style.color = '#fff';
            evidenceTypeSelect.style.backgroundColor = 'rgba(255, 255, 255, 0.1)';
            
            // Fix option styling
            const options = evidenceTypeSelect.querySelectorAll('option');
            options.forEach(option => {
                option.style.color = '#333';
                option.style.backgroundColor = '#fff';
            });
        }
        
        // Fix case number dropdown styling
        const caseNumberSelect = document.getElementById('case-number');
        if (caseNumberSelect) {
            caseNumberSelect.style.color = '#fff';
            caseNumberSelect.style.backgroundColor = 'rgba(255, 255, 255, 0.1)';
            
            const options = caseNumberSelect.querySelectorAll('option');
            options.forEach(option => {
                option.style.color = '#333';
                option.style.backgroundColor = '#fff';
            });
        }
    }

    createCaseModal() {
        // Remove existing modal if it exists
        const existingModal = document.getElementById('case-modal');
        if (existingModal) {
            existingModal.remove();
        }
        
        const modal = document.createElement('div');
        modal.id = 'case-modal';
        modal.className = 'modal';
        modal.innerHTML = `
            <div class="modal-content">
                <div class="modal-header">
                    <h2>📁 Create New Case</h2>
                    <button class="close-btn" onclick="app.hideCaseModal()">&times;</button>
                </div>
                <form id="case-form">
                    <div class="form-group">
                        <label for="case-title">Case Title *</label>
                        <input type="text" id="case-title" name="title" required placeholder="Enter case title...">
                    </div>
                    <div class="form-group">
                        <label for="case-type">Case Type *</label>
                        <select id="case-type" name="type" required>
                            <option value="">Select Case Type</option>
                            <option value="CYBERCRIME">Cybercrime</option>
                            <option value="FRAUD">Online Fraud</option>
                            <option value="HARASSMENT">Cyber Harassment</option>
                            <option value="IDENTITY_THEFT">Identity Theft</option>
                            <option value="DATA_BREACH">Data Breach</option>
                            <option value="MALWARE">Malware Attack</option>
                            <option value="PHISHING">Phishing</option>
                            <option value="OTHER">Other</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label for="case-description">Description</label>
                        <textarea id="case-description" name="description" rows="3" placeholder="Describe the case details..."></textarea>
                    </div>
                    <div class="form-row">
                        <div class="form-group">
                            <label for="incident-date">Incident Date</label>
                            <input type="date" id="incident-date" name="incident_date">
                        </div>
                        <div class="form-group">
                            <label for="case-priority">Priority</label>
                            <select id="case-priority" name="priority">
                                <option value="LOW">Low</option>
                                <option value="MEDIUM" selected>Medium</option>
                                <option value="HIGH">High</option>
                                <option value="CRITICAL">Critical</option>
                            </select>
                        </div>
                    </div>
                    <div class="form-group">
                        <label for="case-location">Location</label>
                        <input type="text" id="case-location" name="location" placeholder="e.g., Kathmandu, Nepal">
                    </div>
                    <div class="form-actions">
                        <button type="button" class="btn btn-secondary" onclick="app.hideCaseModal()">Cancel</button>
                        <button type="submit" class="btn btn-primary">Create Case</button>
                    </div>
                </form>
            </div>
        `;
        document.body.appendChild(modal);
        
        // Attach event listener only once
        const caseForm = document.getElementById('case-form');
        if (caseForm) {
            caseForm.addEventListener('submit', (e) => this.handleCreateCase(e));
        }
        
        // Close modal when clicking outside
        modal.addEventListener('click', (e) => {
            if (e.target === modal) {
                this.hideCaseModal();
            }
        });
    }

    showCreateCaseModal() {
        // Create modal if it doesn't exist
        if (!document.getElementById('case-modal')) {
            this.createCaseModal();
        }
        
        const modal = document.getElementById('case-modal');
        if (modal) {
            modal.classList.add('show');
            modal.style.display = 'flex';
            // Add body class to prevent scrolling
            document.body.classList.add('modal-open');
        } else {
            console.error('Could not find case modal');
        }
    }

    hideCaseModal() {
        const modal = document.getElementById('case-modal');
        if (modal) {
            modal.classList.remove('show');
            setTimeout(() => {
                modal.style.display = 'none';
            }, 300); // Wait for animation to complete
            // Remove body class to restore scrolling
            document.body.classList.remove('modal-open');
            
            // Reset form if it exists
            const caseForm = document.getElementById('case-form');
            if (caseForm) {
                caseForm.reset();
            }
        }
    }

    async handleCreateCase(e) {
        e.preventDefault();
        
        // Prevent multiple submissions
        const submitBtn = e.target.querySelector('button[type="submit"]');
        if (submitBtn.disabled) {
            return; // Already processing
        }
        
        // Disable submit button
        submitBtn.disabled = true;
        const originalText = submitBtn.textContent;
        submitBtn.textContent = 'Creating Case...';
        
        const formData = new FormData(e.target);
        const caseData = Object.fromEntries(formData);
        
        // Validate required fields
        if (!caseData.title || !caseData.type) {
            this.showNotification('Please fill in all required fields', 'error');
            submitBtn.disabled = false;
            submitBtn.textContent = originalText;
            return;
        }
        
        try {
            const token = this.getAuthToken();
            console.log('Creating case with token:', token ? 'Token found' : 'No token');
            console.log('Case data:', caseData);
            
            const response = await fetch('/api/cases', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${token}`
                },
                body: JSON.stringify(caseData)
            });
            
            const result = await response.json();
            console.log('Case creation response:', response.status, result);
            
            if (response.ok && result.success) {
                this.showNotification(`Case ${result.case_number} created successfully!`, 'success');
                this.hideCaseModal();
                await this.loadCases();
            } else {
                this.showNotification(result.message || result.error || 'Failed to create case', 'error');
                // If unauthorized, try to refresh user profile
                if (response.status === 401) {
                    console.log('Unauthorized - attempting to refresh user profile');
                    await this.loadUserProfile();
                }
            }
        } catch (error) {
            console.error('Create case error:', error);
            this.showNotification('Network error. Please try again.', 'error');
        } finally {
            // Re-enable submit button
            submitBtn.disabled = false;
            submitBtn.textContent = originalText;
        }
    }

    async loadCases() {
        try {
            const token = this.getAuthToken();
            const response = await fetch('/api/cases', {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });
            
            if (response.ok) {
                const data = await response.json();
                this.currentCases = data.cases;
                this.displayCases();
            }
        } catch (error) {
            console.error('Load cases error:', error);
        }
    }

    displayCases() {
        const casesDisplay = document.getElementById('cases-display');
        if (!casesDisplay) return;
        
        if (this.currentCases.length === 0) {
            casesDisplay.innerHTML = '<div class="no-data-message"><p>No cases found. Create your first case to get started.</p></div>';
            return;
        }
        
        casesDisplay.innerHTML = this.currentCases.map(case_ => `
            <div class="card case-card" data-case-id="${case_.case_id}">
                <div class="card-header">
                    <div class="case-header-info">
                        <div class="card-icon">
                            <i class="fas fa-folder-open"></i>
                        </div>
                        <div class="card-title">
                            <h4>${case_.case_number}</h4>
                            <span class="case-status status-${case_.status.toLowerCase()}">${case_.status}</span>
                        </div>
                    </div>
                    <div class="case-menu">
                        <button class="btn-icon" onclick="app.toggleCaseMenu('${case_.case_id}')">
                            <i class="fas fa-ellipsis-v"></i>
                        </button>
                        <div class="case-menu-dropdown" id="menu-${case_.case_id}" style="display: none;">
                            <button onclick="app.editCase('${case_.case_id}')">
                                <i class="fas fa-edit"></i> Edit Case
                            </button>
                            <button onclick="app.assignCase('${case_.case_id}')">
                                <i class="fas fa-user-plus"></i> Assign
                            </button>
                            <button onclick="app.resolveCase('${case_.case_id}')">
                                <i class="fas fa-check-circle"></i> Mark Resolved
                            </button>
                            <button onclick="app.closeCase('${case_.case_id}')">
                                <i class="fas fa-times-circle"></i> Close Case
                            </button>
                            <button onclick="app.duplicateCase('${case_.case_id}')">
                                <i class="fas fa-copy"></i> Duplicate
                            </button>
                        </div>
                    </div>
                </div>
                <div class="card-content">
                    <h5>${case_.case_title}</h5>
                    <p class="case-type">
                        <i class="fas fa-tag"></i> ${case_.case_type}
                    </p>
                    <p class="case-description">${case_.case_description || 'No description provided'}</p>
                    
                    <div class="case-meta">
                        <div class="meta-item">
                            <span class="case-priority priority-${case_.priority.toLowerCase()}">
                                <i class="fas fa-flag"></i> ${case_.priority}
                            </span>
                        </div>
                        <div class="meta-item">
                            <span class="case-date">
                                <i class="fas fa-calendar"></i> ${new Date(case_.created_at).toLocaleDateString()}
                            </span>
                        </div>
                        ${case_.incident_date ? `
                        <div class="meta-item">
                            <span class="incident-date">
                                <i class="fas fa-clock"></i> Incident: ${new Date(case_.incident_date).toLocaleDateString()}
                            </span>
                        </div>
                        ` : ''}
                        ${case_.location ? `
                        <div class="meta-item">
                            <span class="case-location">
                                <i class="fas fa-map-marker-alt"></i> ${case_.location}
                            </span>
                        </div>
                        ` : ''}
                    </div>
                    
                    ${case_.creator_name ? `
                    <div class="case-creator">
                        <i class="fas fa-user"></i> Created by: ${case_.creator_name}
                    </div>
                    ` : ''}
                    
                    <div class="case-actions">
                        <button class="btn btn-sm btn-primary" onclick="app.selectCase('${case_.case_number}')">
                            <i class="fas fa-upload"></i> Upload Evidence
                        </button>
                        <button class="btn btn-sm btn-secondary" onclick="app.viewCaseEvidence('${case_.case_number}')">
                            <i class="fas fa-eye"></i> View Evidence
                        </button>
                        <button class="btn btn-sm btn-info" onclick="app.viewCaseDetails('${case_.case_id}')">
                            <i class="fas fa-info-circle"></i> Details
                        </button>
                    </div>
                </div>
            </div>
        `).join('');
    }

    selectCase(caseNumber) {
        const caseSelect = document.getElementById('case-number');
        if (caseSelect) {
            caseSelect.value = caseNumber;
            this.switchTab('upload');
            
            // Show notification that case was selected
            this.showNotification(`📁 Case ${caseNumber} selected for evidence upload`, 'success', 3000);
            
            // Add visual feedback to the selected case dropdown
            caseSelect.style.background = 'rgba(76, 175, 80, 0.2)';
            caseSelect.style.borderColor = '#4CAF50';
            caseSelect.style.animation = 'pulse 2s ease-in-out 2';
            
            // Reset styling after animation
            setTimeout(() => {
                caseSelect.style.background = '';
                caseSelect.style.borderColor = '';
                caseSelect.style.animation = '';
            }, 4000);
            
            // Scroll to the upload section if not visible
            const uploadSection = document.getElementById('upload-content');
            if (uploadSection) {
                uploadSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
            }
        }
    }

    async viewCaseEvidence(caseNumber) {
        try {
            const token = this.getAuthToken();
            const response = await fetch(`/api/cases/${caseNumber}/evidence`, {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });
            
            if (response.ok) {
                const data = await response.json();
                this.displayCaseEvidence(caseNumber, data.evidence);
            } else {
                this.showNotification('Failed to load case evidence', 'error');
            }
        } catch (error) {
            console.error('View case evidence error:', error);
            this.showNotification('Network error. Please try again.', 'error');
        }
    }

    displayCaseEvidence(caseNumber, evidence) {
        // Create modal to show evidence
        const modal = document.createElement('div');
        modal.className = 'modal';
        modal.innerHTML = `
            <div class="modal-content modal-large">
                <div class="modal-header">
                    <h2>📋 Evidence for Case ${caseNumber}</h2>
                    <button class="close-btn" onclick="this.parentElement.parentElement.parentElement.remove()">&times;</button>
                </div>
                <div class="evidence-list">
                    ${evidence.length === 0 ? '<p class="no-data">No evidence uploaded for this case.</p>' : 
                      evidence.map(ev => `
                        <div class="evidence-item">
                            <div class="evidence-header">
                                <h4>${ev.evidence_type}</h4>
                                <span class="evidence-status ${ev.is_verified ? 'verified' : 'unverified'}">
                                    ${ev.is_verified ? '✅ Verified' : '⏳ Pending'}
                                </span>
                            </div>
                            <div class="evidence-details">
                                <p><strong>File:</strong> ${ev.file_path.split('/').pop()}</p>
                                <p><strong>Size:</strong> ${this.formatFileSize(ev.file_size)}</p>
                                <p><strong>Hash:</strong> <code>${ev.file_hash}</code></p>
                                <p><strong>Location:</strong> ${ev.location}</p>
                                <p><strong>Uploaded:</strong> ${new Date(ev.upload_timestamp).toLocaleString()}</p>
                                <p><strong>Description:</strong> ${ev.description || 'No description'}</p>
                            </div>
                        </div>
                      `).join('')
                    }
                </div>
            </div>
        `;
        document.body.appendChild(modal);
        modal.style.display = 'block';
    }

    async handleUpload(e) {
        e.preventDefault();
        
        const formData = new FormData(e.target);
        const fileInput = document.getElementById('evidence-file');
        const file = fileInput.files[0];
        
        if (!file) {
            this.showNotification('Please select a file to upload', 'error');
            return;
        }
        
        const uploadBtn = document.getElementById('upload-btn');
        const progressBar = document.getElementById('upload-progress');
        const progressText = document.getElementById('progress-text');
        
        // Show progress
        uploadBtn.disabled = true;
        uploadBtn.textContent = 'Uploading to Blockchain...';
        progressBar.style.display = 'block';
        progressText.textContent = 'Encrypting and uploading to blockchain...';
        
        try {
            const token = this.getAuthToken();
            const response = await fetch('/api/upload', {
                method: 'POST',
                headers: {
                    'Authorization': `Bearer ${token}`
                },
                body: formData
            });
            
            const result = await response.json();
            
            if (response.ok && result.success) {
                // Show detailed success modal
                this.showUploadSuccessModal(result);
                
                // Reset form
                e.target.reset();
                this.updateFileUploadDisplay(null);
                
                // Immediately refresh evidence list to show the new upload
                await this.loadEvidenceList();
                
                // Show evidence tab notification
                const evidenceTab = document.getElementById('evidence-tab');
                if (evidenceTab) {
                    evidenceTab.style.animation = 'pulse 2s ease-in-out 3';
                    evidenceTab.style.color = '#4CAF50';
                    setTimeout(() => {
                        evidenceTab.style.animation = '';
                        evidenceTab.style.color = '';
                    }, 6000);
                }
                
            } else {
                this.showNotification(result.error || 'Upload failed', 'error');
            }
        } catch (error) {
            console.error('Upload error:', error);
            this.showNotification('Network error. Please try again.', 'error');
        } finally {
            uploadBtn.disabled = false;
            uploadBtn.textContent = 'Upload Evidence';
            progressBar.style.display = 'none';
        }
    }

    showUploadSuccessModal(result) {
        // Create success modal
        const modal = document.createElement('div');
        modal.className = 'modal upload-success-modal';
        modal.innerHTML = `
            <div class="modal-content">
                <div class="modal-header">
                    <h2>🎉 Upload Successful!</h2>
                    <button class="close-btn" onclick="this.parentElement.parentElement.parentElement.remove()">&times;</button>
                </div>
                <div class="upload-success-content">
                    <div class="success-icon">
                        <i class="fas fa-check-circle"></i>
                    </div>
                    <h3>Evidence uploaded successfully!</h3>
                    <div class="upload-details">
                        <div class="detail-item">
                            <span class="label">📁 Evidence ID:</span>
                            <span class="value">${result.evidence_id}</span>
                        </div>
                        <div class="detail-item">
                            <span class="label">🔐 File Hash:</span>
                            <span class="value hash-value">${result.file_hash}</span>
                        </div>
                        ${result.blockchain_tx_hash ? `
                        <div class="detail-item">
                            <span class="label">⛓️ Blockchain TX:</span>
                            <span class="value hash-value">${result.blockchain_tx_hash}</span>
                        </div>
                        ` : ''}
                        <div class="detail-item">
                            <span class="label">🔒 Storage:</span>
                            <span class="value">Encrypted locally + Blockchain metadata</span>
                        </div>
                    </div>
                    <div class="upload-actions">
                        <button class="btn btn-primary" onclick="app.switchTab('evidence'); this.parentElement.parentElement.parentElement.parentElement.remove();">
                            <i class="fas fa-eye"></i> View Evidence
                        </button>
                        <button class="btn btn-secondary" onclick="this.parentElement.parentElement.parentElement.parentElement.remove();">
                            <i class="fas fa-times"></i> Close
                        </button>
                    </div>
                </div>
            </div>
        `;
        
        document.body.appendChild(modal);
        
        // Auto-close after 10 seconds
        setTimeout(() => {
            if (modal.parentElement) {
                modal.remove();
            }
        }, 10000);
    }

    async loadInitialData() {
        await Promise.all([
            this.loadCases(),
            this.loadEvidenceList(),
            this.loadAuditLogs(),
            this.loadSecurityEvents(),
            this.loadAnalytics(),
            this.loadAdvancedAuditData(),
            this.loadSecurityDashboard(),
            this.loadSecurityIncidents(),
            this.loadNetworkAnalysis(),
            this.loadAnalyticsDashboard(),
            this.loadAnalyticsCharts()
        ]);
        
        // Populate case dropdown
        this.populateCaseDropdown();
    }

    async loadAnalyticsDashboard() {
        if (!this.hasPermission('view_analytics')) return;
        
        try {
            const token = this.getAuthToken();
            const timeRange = '7d'; // Default time range
            const response = await fetch(`/api/analytics/dashboard?time_range=${timeRange}`, {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });
            
            if (response.ok) {
                const dashboardData = await response.json();
                this.displayAnalyticsDashboard(dashboardData);
            }
        } catch (error) {
            console.error('Load analytics dashboard error:', error);
        }
    }

    async loadAnalyticsCharts() {
        if (!this.hasPermission('view_analytics')) return;
        
        try {
            const token = this.getAuthToken();
            const timeRange = '7d'; // Default time range
            const response = await fetch(`/api/analytics/charts?time_range=${timeRange}`, {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });
            
            if (response.ok) {
                const chartsData = await response.json();
                this.displayAnalyticsCharts(chartsData);
            }
        } catch (error) {
            console.error('Load analytics charts error:', error);
        }
    }

    displayAnalyticsDashboard(data) {
        // Update evidence metrics
        this.updateElement('total-evidence-count', data.evidence_analytics.overview.total_evidence);
        this.updateElement('blockchain-stored-count', data.evidence_analytics.overview.blockchain_stored);
        this.updateElement('verified-evidence-count', data.evidence_analytics.overview.verified_evidence);
        this.updateElement('recent-uploads-count', data.evidence_analytics.overview.recent_uploads);
        this.updateElement('avg-file-size', this.formatFileSize(data.evidence_analytics.overview.avg_file_size));
        this.updateElement('blockchain-percentage', `${data.evidence_analytics.overview.blockchain_percentage}%`);
        this.updateElement('verification-percentage', `${data.evidence_analytics.overview.verification_percentage}%`);
        
        // Update performance metrics
        this.updateElement('total-actions-count', data.performance_analytics.overview.total_actions);
        this.updateElement('successful-actions-count', data.performance_analytics.overview.successful_actions);
        this.updateElement('success-rate-percentage', `${data.performance_analytics.overview.success_rate}%`);
        this.updateElement('avg-risk-score', data.performance_analytics.overview.avg_risk_score);
        this.updateElement('high-risk-actions-analytics', data.performance_analytics.overview.high_risk_actions);
        
        // Display daily uploads trend
        this.displayDailyUploadsTrend(data.evidence_analytics.daily_uploads);
        
        // Display top users
        this.displayTopUsers(data.user_analytics.top_users);
    }

    displayAnalyticsCharts(data) {
        const charts = data.charts;
        
        // Create Activity Timeline Chart
        if (charts.activity_timeline) {
            this.createChart('activity-timeline-chart', {
                type: 'line',
                data: {
                    labels: charts.activity_timeline.labels,
                    datasets: [{
                        label: 'Activity Count',
                        data: charts.activity_timeline.data,
                        borderColor: '#4CAF50',
                        backgroundColor: 'rgba(76, 175, 80, 0.1)',
                        fill: true
                    }]
                },
                options: {
                    responsive: true,
                    plugins: {
                        title: {
                            display: true,
                            text: 'System Activity Timeline'
                        }
                    },
                    scales: {
                        y: {
                            beginAtZero: true
                        }
                    }
                }
            });
        }
        
        // Create Risk Distribution Chart
        if (charts.risk_distribution) {
            this.createChart('risk-distribution-chart', {
                type: 'doughnut',
                data: {
                    labels: charts.risk_distribution.labels,
                    datasets: [{
                        data: charts.risk_distribution.data,
                        backgroundColor: [
                            '#4CAF50', // LOW - Green
                            '#FF9800', // MEDIUM - Orange
                            '#FF5722', // HIGH - Red
                            '#F44336'  // CRITICAL - Deep Red
                        ]
                    }]
                },
                options: {
                    responsive: true,
                    plugins: {
                        title: {
                            display: true,
                            text: 'Risk Level Distribution'
                        },
                        legend: {
                            position: 'bottom'
                        }
                    }
                }
            });
        }
        
        // Create Evidence Types Chart
        if (charts.evidence_types) {
            this.createChart('evidence-types-chart', {
                type: 'bar',
                data: {
                    labels: charts.evidence_types.labels,
                    datasets: [{
                        label: 'Evidence Count',
                        data: charts.evidence_types.data,
                        backgroundColor: [
                            '#2196F3', '#4CAF50', '#FF9800', '#9C27B0', '#F44336', '#00BCD4'
                        ]
                    }]
                },
                options: {
                    responsive: true,
                    plugins: {
                        title: {
                            display: true,
                            text: 'Evidence Types Distribution'
                        }
                    },
                    scales: {
                        y: {
                            beginAtZero: true
                        }
                    }
                }
            });
        }
        
        // Create Top Actions Chart
        if (charts.top_actions) {
            this.createChart('top-actions-chart', {
                type: 'bar',
                data: {
                    labels: charts.top_actions.labels,
                    datasets: [{
                        label: 'Action Count',
                        data: charts.top_actions.data,
                        backgroundColor: '#673AB7'
                    }]
                },
                options: {
                    responsive: true,
                    indexAxis: 'y',
                    plugins: {
                        title: {
                            display: true,
                            text: 'Most Frequent Actions'
                        }
                    },
                    scales: {
                        x: {
                            beginAtZero: true
                        }
                    }
                }
            });
        }
    }

    createChart(canvasId, config) {
        const canvas = document.getElementById(canvasId);
        if (!canvas) {
            console.warn(`Canvas with ID ${canvasId} not found`);
            return;
        }
        
        // Destroy existing chart if it exists
        if (canvas.chart) {
            canvas.chart.destroy();
        }
        
        // Create new chart
        const ctx = canvas.getContext('2d');
        canvas.chart = new Chart(ctx, config);
    }

    displayDailyUploadsTrend(dailyUploads) {
        const container = document.getElementById('daily-uploads-trend');
        if (!container) return;
        
        if (dailyUploads.length === 0) {
            container.innerHTML = '<p class="no-data">No uploads data available</p>';
            return;
        }
        
        container.innerHTML = `
            <h4>📈 Daily Upload Trend</h4>
            <div class="trend-list">
                ${dailyUploads.map(day => `
                    <div class="trend-item">
                        <div class="trend-date">${new Date(day.date).toLocaleDateString()}</div>
                        <div class="trend-stats">
                            <span class="trend-uploads">📁 ${day.uploads} uploads</span>
                            <span class="trend-size">💾 ${this.formatFileSize(day.total_size)}</span>
                        </div>
                    </div>
                `).join('')}
            </div>
        `;
    }

    displayTopUsers(topUsers) {
        const container = document.getElementById('top-users-analytics');
        if (!container) return;
        
        if (topUsers.length === 0) {
            container.innerHTML = '<p class="no-data">No user activity data available</p>';
            return;
        }
        
        container.innerHTML = `
            <h4>👑 Most Active Users</h4>
            <div class="users-list">
                ${topUsers.map((user, index) => `
                    <div class="user-item">
                        <div class="user-rank">#${index + 1}</div>
                        <div class="user-details">
                            <div class="user-id">👤 ${user.user_id}</div>
                            <div class="user-stats">
                                <span class="user-actions">⚡ ${user.total_actions} actions</span>
                                <span class="user-risk">⚠️ Risk: ${user.avg_risk_score}</span>
                                <span class="user-last-activity">🕒 ${new Date(user.last_activity).toLocaleString()}</span>
                            </div>
                        </div>
                    </div>
                `).join('')}
            </div>
        `;
    }

    async changeAnalyticsTimeRange(timeRange) {
        // Update both dashboard and charts with new time range
        try {
            const token = this.getAuthToken();
            
            // Load dashboard data
            const dashboardResponse = await fetch(`/api/analytics/dashboard?time_range=${timeRange}`, {
                headers: { 'Authorization': `Bearer ${token}` }
            });
            
            // Load charts data
            const chartsResponse = await fetch(`/api/analytics/charts?time_range=${timeRange}`, {
                headers: { 'Authorization': `Bearer ${token}` }
            });
            
            if (dashboardResponse.ok && chartsResponse.ok) {
                const dashboardData = await dashboardResponse.json();
                const chartsData = await chartsResponse.json();
                
                this.displayAnalyticsDashboard(dashboardData);
                this.displayAnalyticsCharts(chartsData);
                
                // Update time range selector
                document.querySelectorAll('.time-range-btn').forEach(btn => {
                    btn.classList.toggle('active', btn.dataset.range === timeRange);
                });
            }
        } catch (error) {
            console.error('Change analytics time range error:', error);
            this.showNotification('❌ Failed to update analytics data', 'error', 5000);
        }
    }

    async loadAnalytics() {
        // Load system health for all users (no special permission required)
        try {
            const response = await fetch('/api/health');
            if (response.ok) {
                const health = await response.json();
                this.displaySystemHealth(health);
            }
        } catch (error) {
            console.error('Load analytics error:', error);
        }
    }

    displaySystemHealth(health) {
        const healthContainer = document.getElementById('system-health');
        if (healthContainer) {
            healthContainer.innerHTML = `
                <div class="card">
                    <div class="card-header">
                        <div class="card-icon">
                            <i class="fas fa-heartbeat"></i>
                        </div>
                        <div class="card-title">System Status: ${health.status.toUpperCase()}</div>
                    </div>
                    <div class="card-content">
                        <div class="health-grid">
                            <div class="health-item">
                                <div class="health-icon">
                                    <i class="fas fa-database"></i>
                                </div>
                                <div class="health-info">
                                    <span class="health-label">Database</span>
                                    <span class="health-value ${health.database_connected ? 'connected' : 'disconnected'}">
                                        ${health.database_connected ? '✅ Connected' : '❌ Disconnected'}
                                    </span>
                                </div>
                            </div>
                            <div class="health-item">
                                <div class="health-icon">
                                    <i class="fas fa-link"></i>
                                </div>
                                <div class="health-info">
                                    <span class="health-label">Blockchain</span>
                                    <span class="health-value ${health.blockchain_connected ? 'connected' : 'disconnected'}">
                                        ${health.blockchain_connected ? '✅ Connected' : '❌ Disconnected'}
                                    </span>
                                </div>
                            </div>
                            <div class="health-item">
                                <div class="health-icon">
                                    <i class="fas fa-code-branch"></i>
                                </div>
                                <div class="health-info">
                                    <span class="health-label">Version</span>
                                    <span class="health-value">${health.version}</span>
                                </div>
                            </div>
                            <div class="health-item">
                                <div class="health-icon">
                                    <i class="fas fa-clock"></i>
                                </div>
                                <div class="health-info">
                                    <span class="health-label">Last Update</span>
                                    <span class="health-value">${new Date(health.timestamp).toLocaleString()}</span>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            `;
        }

        // Also update the header status indicator
        const statusIndicator = document.querySelector('.status-indicator span');
        if (statusIndicator) {
            statusIndicator.textContent = health.blockchain_connected ? 'Blockchain Connected' : 'Blockchain Disconnected';
        }
        
        const statusDot = document.querySelector('.status-dot');
        if (statusDot) {
            statusDot.style.backgroundColor = health.blockchain_connected ? '#4CAF50' : '#f44336';
        }
    }

    startPeriodicUpdates() {
        // Update system health every 30 seconds
        setInterval(() => {
            this.loadAnalytics();
        }, 30000);
        
        // Update security events every 60 seconds
        setInterval(() => {
            this.loadSecurityEvents();
            this.loadSecurityDashboard();
        }, 60000);
        
        // Update security incidents every 2 minutes
        setInterval(() => {
            this.loadSecurityIncidents();
        }, 120000);
        
        // Update network analysis every 5 minutes
        setInterval(() => {
            this.loadNetworkAnalysis();
        }, 300000);
        
        // Update analytics dashboard every 2 minutes
        setInterval(() => {
            this.loadAnalyticsDashboard();
        }, 120000);
        
        // Update analytics charts every 5 minutes
        setInterval(() => {
            this.loadAnalyticsCharts();
        }, 300000);
    }

    // =============================================================================
    // WEBSOCKET AND REAL-TIME FEATURES
    // =============================================================================

    initializeWebSocket() {
        try {
            // Initialize Socket.IO connection
            this.socket = io();
            
            // Connection event handlers
            this.socket.on('connect', () => {
                console.log('Connected to real-time audit monitoring');
                this.showNotification('🔗 Connected to real-time monitoring', 'success', 3000);
                this.joinAuditMonitoring();
            });

            this.socket.on('disconnect', () => {
                console.log('Disconnected from real-time audit monitoring');
                this.showNotification('⚠️ Disconnected from real-time monitoring', 'warning', 3000);
            });

            // Audit monitoring events
            this.socket.on('audit_log_created', (data) => {
                this.handleRealTimeAuditLog(data);
            });

            this.socket.on('recent_audit_logs', (data) => {
                this.displayRecentAuditLogs(data);
            });

            this.socket.on('audit_analytics', (data) => {
                this.updateRealTimeAnalytics(data);
            });

            // Error handling
            this.socket.on('error', (error) => {
                console.error('WebSocket error:', error);
                this.showNotification('❌ Real-time monitoring error', 'error', 5000);
            });

        } catch (error) {
            console.error('Failed to initialize WebSocket:', error);
        }
    }

    joinAuditMonitoring() {
        if (!this.socket || !this.hasPermission('view_audit_logs')) return;
        
        const token = this.getAuthToken();
        this.socket.emit('join_audit_monitoring', { token });
        this.auditMonitoringActive = true;
    }

    handleRealTimeAuditLog(logData) {
        // Add to real-time feed
        this.addToRealTimeFeed(logData);
        
        // Show notification for high-risk events
        if (logData.risk_score >= 60) {
            this.showSecurityAlert(logData);
        }
        
        // Update counters
        this.updateRealTimeCounters(logData);
    }

    addToRealTimeFeed(logData, animate = true) {
        const feedContainer = document.getElementById('real-time-audit-feed');
        if (!feedContainer) return;

        const logElement = document.createElement('div');
        logElement.className = `audit-log-item ${animate ? 'real-time' : 'historical'} ${logData.threat_level.toLowerCase()}`;
        logElement.innerHTML = `
            <div class="audit-log-header">
                <span class="audit-action">${logData.action}</span>
                <span class="audit-timestamp">${new Date(logData.timestamp).toLocaleTimeString()}</span>
                <span class="threat-level ${logData.threat_level.toLowerCase()}">${logData.threat_level}</span>
                ${logData.success === false ? '<span class="audit-failed">FAILED</span>' : ''}
            </div>
            <div class="audit-details">${logData.details}</div>
            <div class="audit-metadata">
                <span class="audit-user">👤 ${logData.performed_by}</span>
                <span class="audit-risk">⚠️ Risk: ${logData.risk_score}/100</span>
                ${animate ? '<span class="audit-live-indicator">🔴 LIVE</span>' : ''}
            </div>
        `;

        // Add to top of feed (before separator if it exists)
        const separator = feedContainer.querySelector('.audit-feed-separator');
        if (separator && animate) {
            feedContainer.insertBefore(logElement, separator);
        } else {
            feedContainer.insertBefore(logElement, feedContainer.firstChild);
        }
        
        // Remove old items (keep only last 25)
        const logItems = feedContainer.querySelectorAll('.audit-log-item');
        if (logItems.length > 25) {
            // Remove the oldest items
            for (let i = 25; i < logItems.length; i++) {
                logItems[i].remove();
            }
        }
        
        // Animate new item only if it's live
        if (animate) {
            logElement.style.animation = 'fadeInDown 0.5s ease-out';
            
            // Add pulse effect for high-risk items
            if (logData.risk_score >= 60) {
                logElement.style.animation = 'fadeInDown 0.5s ease-out, pulse 2s ease-in-out';
            }
        }
    }

    showSecurityAlert(logData) {
        const alertHtml = `
            <div class="security-alert ${logData.threat_level.toLowerCase()}">
                <h4>🚨 Security Alert</h4>
                <p><strong>Action:</strong> ${logData.action}</p>
                <p><strong>User:</strong> ${logData.performed_by}</p>
                <p><strong>Risk Score:</strong> ${logData.risk_score}/100</p>
                <p><strong>Details:</strong> ${logData.details}</p>
            </div>
        `;
        
        this.showNotification(alertHtml, 'error', 10000);
    }

    updateRealTimeCounters(logData) {
        // Update various counters
        this.updateCounter('total-actions-today', 1);
        if (!logData.success) {
            this.updateCounter('failed-actions-today', 1);
        }
        if (logData.risk_score >= 60) {
            this.updateCounter('high-risk-actions-today', 1);
        }
    }

    updateCounter(elementId, increment) {
        const element = document.getElementById(elementId);
        if (element) {
            const currentValue = parseInt(element.textContent) || 0;
            element.textContent = currentValue + increment;
        }
    }

    // =============================================================================
    // ADVANCED AUDIT LOGGING FEATURES
    // =============================================================================

    async loadAdvancedAuditData() {
        if (!this.hasPermission('view_audit_logs')) return;
        
        try {
            // Load advanced audit logs
            await this.loadAdvancedAuditLogs();
            
            // Load recent audit logs for real-time feed
            await this.loadRecentAuditLogs();
            
            // Load audit analytics
            await this.loadAuditAnalytics();
            
            // Load threat detection data
            await this.loadThreatDetection();
            
        } catch (error) {
            console.error('Failed to load advanced audit data:', error);
        }
    }

    async loadRecentAuditLogs() {
        if (!this.hasPermission('view_audit_logs')) return;
        
        try {
            const token = this.getAuthToken();
            const response = await fetch('/api/audit/advanced?limit=20', {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });
            
            if (response.ok) {
                const data = await response.json();
                this.populateInitialAuditFeed(data.audit_logs || []);
            }
        } catch (error) {
            console.error('Failed to load recent audit logs:', error);
        }
    }

    populateInitialAuditFeed(recentLogs) {
        const feedContainer = document.getElementById('real-time-audit-feed');
        if (!feedContainer) return;

        // Clear the "waiting" message
        feedContainer.innerHTML = '';

        // Add recent logs to feed (in reverse order, newest first)
        recentLogs.slice(0, 15).forEach(log => {
            this.addToRealTimeFeed({
                log_id: log.log_id,
                action: log.action,
                performed_by: log.performed_by,
                timestamp: log.timestamp,
                details: log.details,
                risk_score: log.risk_score,
                threat_level: log.threat_level,
                success: log.success
            }, false); // false = don't animate (it's historical data)
        });

        // Add a separator to show where historical data ends
        const separator = document.createElement('div');
        separator.className = 'audit-feed-separator';
        separator.innerHTML = `
            <div class="separator-line"></div>
            <div class="separator-text">📡 Live Feed</div>
            <div class="separator-line"></div>
        `;
        feedContainer.appendChild(separator);
    }

    async loadAdvancedAuditLogs(filters = {}) {
        try {
            const token = this.getAuthToken();
            const params = new URLSearchParams(filters);
            
            const response = await fetch(`/api/audit/advanced?${params}`, {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });
            
            if (response.ok) {
                const data = await response.json();
                this.displayAdvancedAuditLogs(data.audit_logs, data.pagination);
            }
            
        } catch (error) {
            console.error('Failed to load advanced audit logs:', error);
        }
    }

    async loadAuditAnalytics(timeRange = '7d') {
        try {
            const token = this.getAuthToken();
            const response = await fetch(`/api/audit/analytics?time_range=${timeRange}`, {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });
            
            if (response.ok) {
                const data = await response.json();
                this.displayAuditAnalytics(data);
            }
            
        } catch (error) {
            console.error('Failed to load audit analytics:', error);
        }
    }

    displayAdvancedAuditLogs(logs, pagination) {
        const container = document.getElementById('advanced-audit-logs');
        if (!container) return;

        container.innerHTML = logs.map(log => `
            <div class="audit-log-item advanced" data-log-id="${log.log_id}">
                <div class="audit-log-header">
                    <div class="audit-action-info">
                        <span class="audit-action">${log.action}</span>
                        <span class="threat-level ${log.threat_level.toLowerCase()}">${log.threat_level}</span>
                        <span class="risk-score">Risk: ${log.risk_score}/100</span>
                    </div>
                    <div class="audit-timestamp">${new Date(log.timestamp).toLocaleString()}</div>
                </div>
                <div class="audit-details">${log.details}</div>
                <div class="audit-metadata">
                    <div class="audit-user">👤 ${log.performed_by}</div>
                    <div class="audit-location">📍 ${log.ip_address || 'Unknown'}</div>
                    <div class="audit-success">${log.success ? '✅ Success' : '❌ Failed'}</div>
                </div>
                <div class="audit-actions">
                    <button class="btn-secondary" onclick="app.viewAuditLogDetails('${log.log_id}')">View Details</button>
                    <button class="btn-secondary" onclick="app.correlateAuditLog('${log.log_id}')">Correlate</button>
                    <button class="btn-secondary" onclick="app.verifyAuditIntegrity('${log.log_id}')">Verify</button>
                </div>
            </div>
        `).join('');
    }

    displayAuditAnalytics(data) {
        // Update analytics dashboard
        this.updateSecurityMetrics(data.security_metrics || {});
        this.updateComplianceMetrics(data.compliance_metrics || {});
        this.updateActionCounts(data.action_counts || {});
        this.updateRiskDistribution(data.risk_distribution || {});
    }

    updateSecurityMetrics(metrics) {
        this.updateElement('failed-logins-count', metrics.failed_logins || 0);
        this.updateElement('high-risk-actions-count', metrics.high_risk_actions || 0);
        this.updateElement('unique-ips-count', metrics.unique_ips || 0);
    }

    updateComplianceMetrics(metrics) {
        // Update compliance dashboard
        const container = document.getElementById('compliance-metrics');
        if (container) {
            container.innerHTML = `
                <div class="compliance-breakdown">
                    <h4>Compliance Categories</h4>
                    ${Object.entries(metrics.compliance_breakdown || {}).map(([category, count]) => 
                        `<div class="compliance-item">${category}: ${count}</div>`
                    ).join('')}
                </div>
                <div class="data-classification">
                    <h4>Data Classification</h4>
                    ${Object.entries(metrics.data_classification || {}).map(([classification, count]) => 
                        `<div class="classification-item">${classification}: ${count}</div>`
                    ).join('')}
                </div>
            `;
        }
    }

    updateActionCounts(actionCounts) {
        const container = document.getElementById('action-counts');
        if (container) {
            container.innerHTML = Object.entries(actionCounts)
                .map(([action, count]) => `
                    <div class="action-count-item">
                        <span class="action-name">${action}</span>
                        <span class="action-count">${count}</span>
                    </div>
                `).join('');
        }
    }

    updateRiskDistribution(riskDistribution) {
        const container = document.getElementById('risk-distribution');
        if (container) {
            container.innerHTML = Object.entries(riskDistribution)
                .map(([level, count]) => `
                    <div class="risk-level-item ${level.toLowerCase()}">
                        <span class="risk-level">${level}</span>
                        <span class="risk-count">${count}</span>
                    </div>
                `).join('');
        }
    }

    updateElement(elementId, value) {
        const element = document.getElementById(elementId);
        if (element) {
            element.textContent = value;
        }
    }

    async verifyAuditIntegrity(logId) {
        try {
            const token = this.getAuthToken();
            const response = await fetch('/api/audit/integrity-check', {
                method: 'POST',
                headers: {
                    'Authorization': `Bearer ${token}`,
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ log_ids: [logId] })
            });
            
            if (response.ok) {
                const result = await response.json();
                this.showIntegrityResults(result);
            }
            
        } catch (error) {
            console.error('Failed to verify audit integrity:', error);
        }
    }

    showIntegrityResults(results) {
        const message = `
            <div class="integrity-results">
                <h4>🔐 Integrity Verification Results</h4>
                <p>✅ Verified: ${results.integrity_check.verified.length}</p>
                <p>❌ Failed: ${results.integrity_check.failed.length}</p>
                <p>❓ Not Found: ${results.integrity_check.not_found.length}</p>
            </div>
        `;
        
        this.showNotification(message, 'info', 8000);
    }

    async exportAuditLogs(format = 'JSON') {
        try {
            const token = this.getAuthToken();
            const response = await fetch('/api/audit/export', {
                method: 'POST',
                headers: {
                    'Authorization': `Bearer ${token}`,
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ format, filters: {} })
            });
            
            if (response.ok) {
                const result = await response.json();
                this.downloadExportedData(result);
            }
            
        } catch (error) {
            console.error('Failed to export audit logs:', error);
        }
    }

    downloadExportedData(result) {
        const blob = new Blob([result.data], { type: 'application/octet-stream' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = result.filename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
        
        this.showNotification(`📁 Exported ${result.record_count} records as ${result.format}`, 'success', 5000);
    }

    populateCaseDropdown() {
        const caseSelect = document.getElementById('case-number');
        if (caseSelect && this.currentCases.length > 0) {
            caseSelect.innerHTML = '<option value="">Select a case</option>' +
                this.currentCases.map(case_ => 
                    `<option value="${case_.case_number}">${case_.case_number} - ${case_.case_title}</option>`
                ).join('');
        }
    }

    async loadEvidenceList() {
        if (!this.hasPermission('view_evidence')) {
            console.log('No permission to view evidence');
            return;
        }
        
        try {
            const token = this.getAuthToken();
            console.log('Loading evidence list with token:', token ? 'Token found' : 'No token');
            
            const response = await fetch('/api/evidence', {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });
            
            console.log('Evidence list response:', response.status);
            
            if (response.ok) {
                const data = await response.json();
                console.log('Evidence data received:', data);
                this.currentEvidence = data.evidence;
                this.displayEvidenceList(data.evidence, data.pagination);
            } else {
                console.error('Failed to load evidence list:', response.status);
            }
        } catch (error) {
            console.error('Load evidence list error:', error);
        }
    }

    displayEvidenceList(evidenceList, pagination) {
        const evidenceDisplay = document.getElementById('evidence-display');
        if (!evidenceDisplay) return;
        
        if (evidenceList.length === 0) {
            evidenceDisplay.innerHTML = `
                <div class="no-data">
                    <div class="no-data-icon">📁</div>
                    <h3>No Evidence Found</h3>
                    <p>No evidence has been uploaded yet. Start by uploading your first piece of evidence.</p>
                    <button class="btn btn-primary" onclick="app.switchTab('upload')">
                        <i class="fas fa-cloud-upload-alt"></i> Upload Evidence
                    </button>
                </div>
            `;
            return;
        }
        
        evidenceDisplay.innerHTML = `
            <div class="evidence-grid">
                ${evidenceList.map(evidence => `
                    <div class="evidence-card card" data-evidence-id="${evidence.evidence_id}">
                        <div class="evidence-header">
                            <div class="evidence-type-icon">
                                ${this.getEvidenceTypeIcon(evidence.evidence_type)}
                            </div>
                            <div class="evidence-status">
                                <span class="status-badge ${evidence.blockchain_verified ? 'verified' : 'pending'}">
                                    ${evidence.blockchain_verified ? '⛓️ On Blockchain' : '📤 Local Only'}
                                </span>
                                ${evidence.is_verified ? '<span class="status-badge verified">✅ Verified</span>' : ''}
                            </div>
                        </div>
                        
                        <div class="evidence-content">
                            <h4 class="evidence-title">${evidence.evidence_type}</h4>
                            <p class="evidence-case">
                                <i class="fas fa-folder"></i> ${evidence.case_number}
                            </p>
                            <p class="evidence-description">
                                ${evidence.description || 'No description provided'}
                            </p>
                            
                            <div class="evidence-meta">
                                <div class="meta-row">
                                    <span class="meta-label">File:</span>
                                    <span class="meta-value">${evidence.file_name}</span>
                                </div>
                                <div class="meta-row">
                                    <span class="meta-label">Size:</span>
                                    <span class="meta-value">${evidence.file_size_formatted}</span>
                                </div>
                                <div class="meta-row">
                                    <span class="meta-label">Hash:</span>
                                    <span class="meta-value hash-value">${evidence.file_hash.substring(0, 16)}...</span>
                                </div>
                                <div class="meta-row">
                                    <span class="meta-label">Uploaded:</span>
                                    <span class="meta-value">${evidence.upload_date_formatted}</span>
                                </div>
                                <div class="meta-row">
                                    <span class="meta-label">Location:</span>
                                    <span class="meta-value">${evidence.location}</span>
                                </div>
                                ${evidence.uploader_name ? `
                                <div class="meta-row">
                                    <span class="meta-label">By:</span>
                                    <span class="meta-value">${evidence.uploader_name}</span>
                                </div>
                                ` : ''}
                            </div>
                        </div>
                        
                        <div class="evidence-actions">
                            <button class="btn btn-sm btn-primary" onclick="app.viewEvidence('${evidence.evidence_id}')">
                                <i class="fas fa-eye"></i> View
                            </button>
                            ${this.hasPermission('download_evidence') ? `
                            <button class="btn btn-sm btn-secondary" onclick="app.downloadEvidence('${evidence.evidence_id}')">
                                <i class="fas fa-download"></i> Download
                            </button>
                            ` : ''}
                            ${evidence.blockchain_verified ? `
                            <button class="btn btn-sm btn-info" onclick="app.viewBlockchainInfo('${evidence.evidence_id}')">
                                <i class="fas fa-link"></i> Blockchain
                            </button>
                            ` : `
                            ${this.hasPermission('upload_evidence') ? `
                            <button class="btn btn-sm btn-warning" onclick="app.storeInBlockchain('${evidence.evidence_id}')">
                                <i class="fas fa-link"></i> Store in Blockchain
                            </button>
                            ` : ''}
                            `}
                            ${this.hasPermission('verify_evidence') && !evidence.is_verified ? `
                            <button class="btn btn-sm btn-success" onclick="app.verifyEvidence('${evidence.evidence_id}')">
                                <i class="fas fa-check-circle"></i> Verify
                            </button>
                            ` : ''}
                        </div>
                    </div>
                `).join('')}
            </div>
            
            ${pagination && pagination.has_more ? `
            <div class="pagination-controls">
                <button class="btn btn-secondary" onclick="app.loadMoreEvidence()">
                    <i class="fas fa-plus"></i> Load More Evidence
                </button>
                <span class="pagination-info">
                    Showing ${evidenceList.length} of ${pagination.total} items
                </span>
            </div>
            ` : ''}
        `;
    }

    getEvidenceTypeIcon(type) {
        const icons = {
            'IMAGE': '📷',
            'VIDEO': '🎥', 
            'DOCUMENT': '📄',
            'AUDIO': '🎵',
            'EMAIL': '📧',
            'CHAT_LOG': '💬',
            'SCREENSHOT': '📱',
            'FORENSIC_IMAGE': '🔍',
            'LOG_FILE': '📝',
            'OTHER': '📦'
        };
        return icons[type] || '📁';
    }

    async viewEvidence(evidenceId) {
        try {
            const token = this.getAuthToken();
            const response = await fetch(`/api/evidence/${evidenceId}`, {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });
            
            if (response.ok) {
                const data = await response.json();
                this.showEvidenceModal(data.evidence);
            } else {
                this.showNotification('Failed to load evidence details', 'error');
            }
        } catch (error) {
            console.error('View evidence error:', error);
            this.showNotification('Network error. Please try again.', 'error');
        }
    }

    async downloadEvidence(evidenceId) {
        try {
            this.showNotification('Preparing download...', 'info');
            
            const token = this.getAuthToken();
            const response = await fetch(`/api/evidence/${evidenceId}/download`, {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });
            
            if (response.ok) {
                const blob = await response.blob();
                const url = window.URL.createObjectURL(blob);
                
                // Try to get the filename from the Content-Disposition header
                const contentDisposition = response.headers.get('Content-Disposition');
                let filename = `evidence_${evidenceId}`;
                
                if (contentDisposition) {
                    const filenameMatch = contentDisposition.match(/filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/);
                    if (filenameMatch && filenameMatch[1]) {
                        filename = filenameMatch[1].replace(/['"]/g, '');
                    }
                }
                
                const a = document.createElement('a');
                a.style.display = 'none';
                a.href = url;
                a.download = filename;
                document.body.appendChild(a);
                a.click();
                
                // Clean up
                setTimeout(() => {
                    window.URL.revokeObjectURL(url);
                    document.body.removeChild(a);
                }, 100);
                
                this.showNotification('Evidence downloaded successfully', 'success');
            } else {
                let errorMessage = 'Download failed';
                try {
                    const error = await response.json();
                    errorMessage = error.error || errorMessage;
                } catch (e) {
                    errorMessage = `Download failed: ${response.status} ${response.statusText}`;
                }
                this.showNotification(errorMessage, 'error');
            }
        } catch (error) {
            console.error('Download evidence error:', error);
            this.showNotification('Download failed. Network error occurred.', 'error');
        }
    }

    async viewBlockchainInfo(evidenceId) {
        try {
            const token = this.getAuthToken();
            const response = await fetch(`/api/blockchain/evidence-trace/${evidenceId}`, {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });
            
            if (response.ok) {
                const data = await response.json();
                this.showBlockchainInfoModal(data.blockchain_trace);
            } else {
                this.showNotification('Failed to load blockchain information', 'error');
            }
        } catch (error) {
            console.error('View blockchain info error:', error);
            this.showNotification('Failed to load blockchain information', 'error');
        }
    }

    async storeInBlockchain(evidenceId) {
        try {
            console.log('Store in blockchain clicked for evidence:', evidenceId);
            // Show beautiful confirmation modal instead of console confirm
            this.showBlockchainConfirmModal(evidenceId);
        } catch (error) {
            console.error('Error showing blockchain confirmation modal:', error);
            this.showNotification('Error showing confirmation dialog', 'error');
        }
    }

    showBlockchainConfirmModal(evidenceId) {
        try {
            console.log('Creating blockchain confirmation modal for evidence:', evidenceId);
            const modal = document.createElement('div');
            modal.className = 'modal blockchain-confirm-modal';
            modal.innerHTML = `
            <div class="modal-content">
                <div class="modal-header">
                    <h2>⛓️ Store Evidence in Blockchain</h2>
                    <button class="close-btn" onclick="this.parentElement.parentElement.parentElement.remove()">
                        <i class="fas fa-times"></i>
                    </button>
                </div>
                <div class="confirm-content">
                    <div class="confirm-icon">
                        <i class="fas fa-exclamation-triangle"></i>
                    </div>
                    <h3>Are you sure?</h3>
                    <p>This action will permanently store the evidence metadata and hash on the blockchain. This operation:</p>
                    <ul class="confirm-details">
                        <li><i class="fas fa-check"></i> Creates an immutable record on the blockchain</li>
                        <li><i class="fas fa-check"></i> Enables tamper-proof verification</li>
                        <li><i class="fas fa-check"></i> Provides cryptographic proof of integrity</li>
                        <li><i class="fas fa-exclamation-triangle"></i> <strong>Cannot be undone</strong></li>
                    </ul>
                    <div class="warning-note">
                        <i class="fas fa-info-circle"></i>
                        <span>This action requires blockchain transaction fees and may take a few moments to complete.</span>
                    </div>
                </div>
                <div class="modal-footer">
                    <button class="btn btn-warning" onclick="console.log('Button clicked!'); app.confirmStoreInBlockchain('${evidenceId}');">
                        <i class="fas fa-link"></i> Yes, Store in Blockchain
                    </button>
                    <button class="btn btn-secondary" onclick="this.parentElement.parentElement.parentElement.remove()">
                        <i class="fas fa-times"></i> Cancel
                    </button>
                </div>
            </div>
        `;
            document.body.appendChild(modal);
            modal.classList.add('active');
            console.log('Blockchain confirmation modal created and displayed');
        } catch (error) {
            console.error('Error creating blockchain confirmation modal:', error);
            this.showNotification('Error displaying confirmation dialog', 'error');
        }
    }

    async confirmStoreInBlockchain(evidenceId) {
        try {
            console.log('=== CONFIRM STORE IN BLOCKCHAIN CLICKED ===');
            console.log('Evidence ID:', evidenceId);
            
            // Close confirmation modal
            const confirmModal = document.querySelector('.blockchain-confirm-modal');
            if (confirmModal) {
                console.log('Closing confirmation modal');
                confirmModal.remove();
            }
            
            console.log('Showing notification...');
            this.showNotification('Storing evidence in blockchain...', 'info');
            
            const token = this.getAuthToken();
            console.log('Getting auth token:', token ? 'Token found' : 'No token');
            console.log('Making API call to store evidence in blockchain:', evidenceId);
            
            const response = await fetch(`/api/evidence/${evidenceId}/store-blockchain`, {
                method: 'POST',
                headers: {
                    'Authorization': `Bearer ${token}`,
                    'Content-Type': 'application/json'
                }
            });
            
            console.log('API Response received - Status:', response.status);
            console.log('Response OK:', response.ok);
            
            if (response.ok) {
                const data = await response.json();
                console.log('Success response:', data);
                this.showNotification('Evidence successfully stored in blockchain!', 'success');
                
                // Refresh the evidence list to show updated status
                this.loadEvidenceList();
                
                // Show success details
                this.showBlockchainStoreSuccessModal(data);
            } else {
                let errorMessage = 'Failed to store evidence in blockchain';
                try {
                    const error = await response.json();
                    console.log('Error response:', error);
                    errorMessage = error.error || errorMessage;
                } catch (e) {
                    errorMessage = `Storage failed: ${response.status} ${response.statusText}`;
                }
                this.showNotification(errorMessage, 'error');
            }
        } catch (error) {
            console.error('Store in blockchain error:', error);
            this.showNotification('Network error occurred while storing in blockchain', 'error');
        }
    }

    showBlockchainStoreSuccessModal(data) {
        const modal = document.createElement('div');
        modal.className = 'modal blockchain-store-success-modal';
        modal.innerHTML = `
            <div class="modal-content">
                <div class="modal-header">
                    <h2>⛓️ Successfully Stored in Blockchain</h2>
                    <button class="close-btn" onclick="this.parentElement.parentElement.parentElement.remove()">
                        <i class="fas fa-times"></i>
                    </button>
                </div>
                <div class="success-content">
                    <div class="success-icon">
                        <i class="fas fa-check-circle"></i>
                    </div>
                    <h3>Evidence Stored Successfully!</h3>
                    <p>Your evidence has been permanently stored on the blockchain for integrity verification.</p>
                    
                    <div class="blockchain-details">
                        <div class="detail-item">
                            <span class="label">Transaction Hash:</span>
                            <span class="value hash-value">${data.blockchain_tx_hash}</span>
                        </div>
                        <div class="detail-item">
                            <span class="label">Block Number:</span>
                            <span class="value">${data.blockchain_block}</span>
                        </div>
                        <div class="detail-item">
                            <span class="label">Gas Used:</span>
                            <span class="value">${data.gas_used?.toLocaleString() || 'N/A'}</span>
                        </div>
                        <div class="detail-item">
                            <span class="label">Status:</span>
                            <span class="value">
                                <span class="status-badge verified">✅ Confirmed</span>
                            </span>
                        </div>
                    </div>
                </div>
                <div class="modal-footer">
                    <button class="btn btn-info" onclick="window.open('http://localhost:8545/tx/${data.blockchain_tx_hash}', '_blank')">
                        <i class="fas fa-external-link-alt"></i> View on Blockchain
                    </button>
                    <button class="btn btn-secondary" onclick="this.parentElement.parentElement.parentElement.remove()">
                        <i class="fas fa-times"></i> Close
                    </button>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
        modal.style.display = 'block';
    }

    showBlockchainInfoModal(blockchainTrace) {
        const evidence = blockchainTrace.evidence_info;
        const verification = blockchainTrace.blockchain_verification;
        const txDetails = blockchainTrace.transaction_details;
        
        const modal = document.createElement('div');
        modal.className = 'modal';
        modal.innerHTML = `
            <div class="modal-content modal-large">
                <div class="modal-header">
                    <h2>⛓️ Blockchain Information</h2>
                    <button class="close-btn" onclick="this.parentElement.parentElement.parentElement.remove()">&times;</button>
                </div>
                <div class="evidence-details-view">
                    <div class="evidence-detail-section">
                        <h3>📊 Verification Status</h3>
                        <div class="detail-grid">
                            <div class="detail-item">
                                <span class="detail-label">Status:</span>
                                <span class="detail-value">
                                    <span class="status-badge ${verification.status === 'VERIFIED' ? 'verified' : 'pending'}">
                                        ${verification.status === 'VERIFIED' ? '✅' : '❌'} ${verification.status}
                                    </span>
                                </span>
                            </div>
                            <div class="detail-item">
                                <span class="detail-label">Confidence:</span>
                                <span class="detail-value">${verification.confidence || 'N/A'}</span>
                            </div>
                            <div class="detail-item">
                                <span class="detail-label">Message:</span>
                                <span class="detail-value">${verification.message || 'N/A'}</span>
                            </div>
                        </div>
                    </div>
                    
                    ${txDetails.hash ? `
                    <div class="evidence-detail-section">
                        <h3>🔗 Transaction Details</h3>
                        <div class="detail-grid">
                            <div class="detail-item">
                                <span class="detail-label">Transaction Hash:</span>
                                <span class="detail-value hash-value">${txDetails.hash}</span>
                            </div>
                            <div class="detail-item">
                                <span class="detail-label">Block Number:</span>
                                <span class="detail-value">${txDetails.block_number}</span>
                            </div>
                            <div class="detail-item">
                                <span class="detail-label">Status:</span>
                                <span class="detail-value">
                                    <span class="status-badge ${txDetails.status === 'Success' ? 'verified' : 'pending'}">
                                        ${txDetails.status === 'Success' ? '✅' : '❌'} ${txDetails.status}
                                    </span>
                                </span>
                            </div>
                            <div class="detail-item">
                                <span class="detail-label">Gas Used:</span>
                                <span class="detail-value">${txDetails.gas_used.toLocaleString()}</span>
                            </div>
                            <div class="detail-item">
                                <span class="detail-label">Confirmations:</span>
                                <span class="detail-value">${txDetails.confirmation_blocks}</span>
                            </div>
                        </div>
                    </div>
                    ` : ''}
                    
                    <div class="evidence-detail-section">
                        <h3>🔒 Integrity Check</h3>
                        <div class="detail-grid">
                            <div class="detail-item">
                                <span class="detail-label">Transaction Exists:</span>
                                <span class="detail-value">
                                    ${blockchainTrace.integrity_check.transaction_exists ? 
                                        '<span class="status-badge verified">✅ Yes</span>' : 
                                        '<span class="status-badge pending">❌ No</span>'
                                    }
                                </span>
                            </div>
                            <div class="detail-item">
                                <span class="detail-label">Hash Verification:</span>
                                <span class="detail-value">
                                    ${blockchainTrace.integrity_check.hash_verification ? 
                                        '<span class="status-badge verified">✅ Verified</span>' : 
                                        '<span class="status-badge pending">❌ Mismatch</span>'
                                    }
                                </span>
                            </div>
                            <div class="detail-item">
                                <span class="detail-label">Tamper Evidence:</span>
                                <span class="detail-value">
                                    ${blockchainTrace.integrity_check.tamper_evident ? 
                                        '<span class="status-badge verified">✅ Protected</span>' : 
                                        '<span class="status-badge pending">❌ Vulnerable</span>'
                                    }
                                </span>
                            </div>
                        </div>
                    </div>
                </div>
                
                <div class="modal-footer">
                    ${txDetails.hash ? `
                    <button class="btn btn-info" onclick="window.open('http://localhost:8545/tx/${txDetails.hash}', '_blank')">
                        <i class="fas fa-external-link-alt"></i> View in Explorer
                    </button>
                    ` : ''}
                    <button class="btn btn-secondary" onclick="this.parentElement.parentElement.parentElement.remove()">
                        <i class="fas fa-times"></i> Close
                    </button>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
        modal.style.display = 'block';
    }

    showEvidenceModal(evidence) {
        const modal = document.createElement('div');
        modal.className = 'modal evidence-view-modal';
        modal.innerHTML = `
            <div class="modal-content modal-large evidence-modal-content">
                <div class="modal-header">
                    <div class="modal-title">
                        <div class="evidence-type-icon-large">
                            ${this.getEvidenceTypeIcon(evidence.evidence_type)}
                        </div>
                        <div class="modal-title-text">
                            <h2>Evidence Details</h2>
                            <p class="evidence-id-display">ID: ${evidence.evidence_id}</p>
                        </div>
                    </div>
                    <button class="close-btn" onclick="this.parentElement.parentElement.parentElement.remove()">
                        <i class="fas fa-times"></i>
                    </button>
                </div>
                
                <div class="evidence-details-view">
                    <div class="evidence-modal-grid">
                        <div class="evidence-detail-section">
                            <div class="section-title">
                                <i class="fas fa-info-circle"></i>
                                <h3>Basic Information</h3>
                            </div>
                            <div class="detail-grid">
                                <div class="detail-item">
                                    <span class="detail-label">Case Number:</span>
                                    <span class="detail-value case-number">${evidence.case_number}</span>
                                </div>
                                <div class="detail-item">
                                    <span class="detail-label">Evidence Type:</span>
                                    <span class="detail-value">${evidence.evidence_type}</span>
                                </div>
                                <div class="detail-item">
                                    <span class="detail-label">Location:</span>
                                    <span class="detail-value">${evidence.location}</span>
                                </div>
                                <div class="detail-item">
                                    <span class="detail-label">Uploaded By:</span>
                                    <span class="detail-value">${evidence.uploader_name || 'Unknown'}</span>
                                </div>
                            </div>
                        </div>
                        
                        <div class="evidence-detail-section">
                            <div class="section-title">
                                <i class="fas fa-file-alt"></i>
                                <h3>File Information</h3>
                            </div>
                            <div class="detail-grid">
                                <div class="detail-item">
                                    <span class="detail-label">File Name:</span>
                                    <span class="detail-value filename">${evidence.file_name || 'Unknown'}</span>
                                </div>
                                <div class="detail-item">
                                    <span class="detail-label">File Size:</span>
                                    <span class="detail-value">${evidence.file_size_formatted || this.formatFileSize(evidence.file_size)}</span>
                                </div>
                                <div class="detail-item">
                                    <span class="detail-label">SHA-256 Hash:</span>
                                    <span class="detail-value hash-value">${evidence.file_hash}</span>
                                </div>
                            </div>
                        </div>
                    </div>
                    
                    <div class="evidence-detail-section blockchain-section">
                        <div class="section-title">
                            <i class="fas fa-link"></i>
                            <h3>Blockchain Status</h3>
                        </div>
                        <div class="blockchain-status-display">
                            <div class="blockchain-status-card">
                                <div class="status-indicator ${evidence.blockchain_verified ? 'verified' : 'pending'}">
                                    ${evidence.blockchain_verified ? '✅' : '❌'}
                                </div>
                                <div class="status-details">
                                    <h4>${evidence.blockchain_verified ? 'Stored on Blockchain' : 'Not on Blockchain'}</h4>
                                    <p>${evidence.blockchain_verified ? 
                                        'This evidence has been permanently stored on the blockchain for integrity verification.' : 
                                        'This evidence is stored locally but not yet on the blockchain.'
                                    }</p>
                                    ${evidence.blockchain_tx_hash ? `
                                    <div class="tx-hash-display">
                                        <small>Transaction: ${evidence.blockchain_tx_hash}</small>
                                    </div>
                                    ` : ''}
                                </div>
                            </div>
                        </div>
                    </div>
                    
                    <div class="evidence-detail-section">
                        <div class="section-title">
                            <i class="fas fa-clock"></i>
                            <h3>Timeline</h3>
                        </div>
                        <div class="timeline-display">
                            <div class="timeline-item">
                                <div class="timeline-icon">📤</div>
                                <div class="timeline-content">
                                    <h4>Uploaded</h4>
                                    <p>${evidence.upload_date_formatted || new Date(evidence.upload_timestamp).toLocaleString()}</p>
                                </div>
                            </div>
                            ${evidence.is_verified ? `
                            <div class="timeline-item">
                                <div class="timeline-icon">✅</div>
                                <div class="timeline-content">
                                    <h4>Verified</h4>
                                    <p>${new Date(evidence.verified_at).toLocaleString()}</p>
                                </div>
                            </div>
                            ` : ''}
                        </div>
                    </div>
                    
                    ${evidence.description ? `
                    <div class="evidence-detail-section">
                        <div class="section-title">
                            <i class="fas fa-comment-alt"></i>
                            <h3>Description</h3>
                        </div>
                        <div class="description-display">
                            <p>${evidence.description}</p>
                        </div>
                    </div>
                    ` : ''}
                </div>
                
                <div class="modal-footer">
                    <div class="footer-actions">
                        ${this.hasPermission('download_evidence') ? `
                        <button class="btn btn-primary" onclick="app.downloadEvidence('${evidence.evidence_id}')">
                            <i class="fas fa-download"></i> Download File
                        </button>
                        ` : ''}
                        ${evidence.blockchain_verified ? `
                        <button class="btn btn-info" onclick="app.viewBlockchainInfo('${evidence.evidence_id}')">
                            <i class="fas fa-link"></i> Blockchain Info
                        </button>
                        ` : `
                        ${this.hasPermission('upload_evidence') ? `
                        <button class="btn btn-warning" onclick="app.storeInBlockchain('${evidence.evidence_id}')">
                            <i class="fas fa-link"></i> Store in Blockchain
                        </button>
                        ` : ''}
                        `}
                        <button class="btn btn-secondary" onclick="this.parentElement.parentElement.parentElement.remove()">
                            <i class="fas fa-times"></i> Close
                        </button>
                    </div>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
        modal.style.display = 'block';
    }

    async loadAuditLogs() {
        if (!this.hasPermission('view_audit_logs')) return;
        
        try {
            const token = this.getAuthToken();
            const response = await fetch('/api/audit-logs', {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });
            
            if (response.ok) {
                const data = await response.json();
                console.log('Audit logs data:', data);
                // Handle both direct array and object with logs property
                const logs = Array.isArray(data) ? data : (data.logs || []);
                this.displayAuditLogs(logs);
            } else {
                console.error('Failed to load audit logs:', response.status, response.statusText);
                const errorText = await response.text();
                console.error('Error details:', errorText);
                this.showNotification('❌ Failed to load audit logs', 'error', 5000);
            }
        } catch (error) {
            console.error('Load audit logs error:', error);
            this.showNotification('❌ Error loading audit logs', 'error', 5000);
        }
    }

    async loadSecurityEvents() {
        if (!this.hasPermission('view_security_events')) return;
        
        try {
            const token = this.getAuthToken();
            const response = await fetch('/api/security/events', {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });
            
            if (response.ok) {
                const events = await response.json();
                this.displaySecurityEvents(events);
            }
        } catch (error) {
            console.error('Load security events error:', error);
        }
    }

    async loadSecurityDashboard() {
        if (!this.hasPermission('view_security_events')) return;
        
        try {
            const token = this.getAuthToken();
            const response = await fetch('/api/security/dashboard', {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });
            
            if (response.ok) {
                const dashboardData = await response.json();
                this.displaySecurityDashboard(dashboardData);
            }
        } catch (error) {
            console.error('Load security dashboard error:', error);
        }
    }

    async loadSecurityIncidents() {
        if (!this.hasPermission('view_security_events')) return;
        
        try {
            const token = this.getAuthToken();
            const response = await fetch('/api/security/incidents', {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });
            
            if (response.ok) {
                const incidents = await response.json();
                this.displaySecurityIncidents(incidents);
            }
        } catch (error) {
            console.error('Load security incidents error:', error);
        }
    }

    async loadNetworkAnalysis() {
        if (!this.hasPermission('view_security_events')) return;
        
        try {
            const token = this.getAuthToken();
            const response = await fetch('/api/security/network-analysis', {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });
            
            if (response.ok) {
                const networkData = await response.json();
                this.displayNetworkAnalysis(networkData);
            }
        } catch (error) {
            console.error('Load network analysis error:', error);
        }
    }

    displaySecurityDashboard(data) {
        // Update security metrics on main dashboard
        this.updateElement('active-threats-count', data.active_threats.count);
        this.updateElement('failed-logins-count', data.failed_logins.total_failed);
        this.updateElement('high-risk-actions-count', data.high_risk_actions.count);
        this.updateElement('off-hours-activity-count', data.off_hours_activity.action_count);
        
        // Display only critical/high threats (summary view)
        this.displayActiveThreats(data.active_threats.critical_alerts, true);
        
        // Display threat distribution chart
        this.displayThreatDistribution(data.threat_distribution);
        
        // Display IP analysis (now renamed to suspicious_ips)
        this.displayIPAnalysis(data.suspicious_ips);
        
        // Display blockchain security status
        this.displayBlockchainSecurity(data.blockchain_security);
    }

    displayActiveThreats(threats, summaryView = false) {
        const container = document.getElementById('active-threats-container');
        if (!container) return;
        
        if (threats.length === 0) {
            container.innerHTML = `
                <div class="no-threats">
                    <div class="security-status-good">
                        <i class="fas fa-shield-alt"></i>
                        <h3>${summaryView ? 'No Critical Threats' : 'No Active Threats'}</h3>
                        <p>${summaryView ? 'Only critical and high severity threats are shown here' : 'All systems are secure'}</p>
                        ${summaryView ? '<p><small>View "Security Incidents Management" for all threats</small></p>' : ''}
                    </div>
                </div>
            `;
            return;
        }
        
        container.innerHTML = `
            ${summaryView ? `
                <div class="alert alert-info" style="margin-bottom: 1rem;">
                    <i class="fas fa-info-circle"></i>
                    <strong>Summary View:</strong> Showing only critical and high severity threats. 
                    <a href="#" onclick="app.showTab('security'); app.scrollToElement('security-incidents-container')">View all incidents →</a>
                </div>
            ` : ''}
            <div class="threats-grid">
                ${threats.map(threat => `
                    <div class="threat-card severity-${threat.severity.toLowerCase()}">
                        <div class="threat-header">
                            <span class="threat-type">${threat.threat_type}</span>
                            <span class="threat-severity ${threat.severity.toLowerCase()}">${threat.severity}</span>
                            ${summaryView ? '<span class="threat-badge">CRITICAL ALERT</span>' : ''}
                        </div>
                        <div class="threat-description">
                            ${threat.description}
                        </div>
                        <div class="threat-details">
                            <div class="threat-user">👤 ${threat.user_id || 'Unknown'}</div>
                            <div class="threat-ip">🌐 ${threat.ip_address || 'Unknown'}</div>
                            <div class="threat-time">🕒 ${new Date(threat.detected_at).toLocaleString()}</div>
                        </div>
                        <div class="threat-actions">
                            <button class="btn btn-small btn-primary" onclick="app.resolveIncident('${threat.alert_id}')">
                                ${summaryView ? 'Quick Resolve' : 'Resolve'}
                            </button>
                            ${summaryView ? `
                                <button class="btn btn-small btn-secondary" onclick="app.viewIncidentDetails('${threat.alert_id}')">
                                    Details
                                </button>
                            ` : `
                                <button class="btn btn-small btn-secondary" onclick="app.markFalsePositive('${threat.alert_id}')">
                                    False Positive
                                </button>
                            `}
                        </div>
                    </div>
                `).join('')}
            </div>
        `;
    }

    displaySecurityIncidents(incidents) {
        const container = document.getElementById('security-incidents-container');
        if (!container) return;
        
        container.innerHTML = `
            <div class="alert alert-info" style="margin-bottom: 1rem;">
                <i class="fas fa-info-circle"></i>
                <strong>Incident Management:</strong> Comprehensive view of all security incidents with full management capabilities.
            </div>
            
            <div class="incidents-summary">
                <div class="incident-stats">
                    <div class="stat-card active-incidents">
                        <h3>${incidents.total_active}</h3>
                        <p>Active Incidents</p>
                        <small>Requiring attention</small>
                    </div>
                    <div class="stat-card resolved-incidents">
                        <h3>${incidents.total_resolved}</h3>
                        <p>Resolved Incidents</p>
                        <small>Successfully handled</small>
                    </div>
                    <div class="stat-card incident-actions">
                        <h3>${incidents.total_active + incidents.total_resolved}</h3>
                        <p>Total Incidents</p>
                        <small>All time</small>
                    </div>
                </div>
            </div>
            
            <div class="incidents-tabs">
                <button class="tab-btn active" onclick="app.showIncidentsTab('active')">
                    <i class="fas fa-exclamation-triangle"></i>
                    Active (${incidents.total_active})
                </button>
                <button class="tab-btn" onclick="app.showIncidentsTab('resolved')">
                    <i class="fas fa-check-circle"></i>
                    Resolved (${incidents.total_resolved})
                </button>
            </div>
            
            <div id="active-incidents" class="incidents-list">
                ${this.renderIncidentsList(incidents.active_incidents, true)}
            </div>
            
            <div id="resolved-incidents" class="incidents-list" style="display: none;">
                ${this.renderIncidentsList(incidents.resolved_incidents, false)}
            </div>
        `;
    }

    renderIncidentsList(incidents, isActive = true) {
        if (incidents.length === 0) {
            return `<div class="no-incidents">
                <div class="no-incidents-icon">
                    <i class="fas fa-${isActive ? 'shield-alt' : 'clipboard-check'}"></i>
                </div>
                <h3>No ${isActive ? 'Active' : 'Resolved'} Incidents</h3>
                <p>${isActive ? 'No incidents requiring attention' : 'No resolved incidents in records'}</p>
            </div>`;
        }
        
        return incidents.map(incident => `
            <div class="incident-item severity-${incident.severity.toLowerCase()} ${isActive ? 'active-incident' : 'resolved-incident'}">
                <div class="incident-header">
                    <div class="incident-type-info">
                        <span class="incident-type">${incident.threat_type}</span>
                        <span class="incident-severity ${incident.severity.toLowerCase()}">${incident.severity}</span>
                        <span class="incident-status ${incident.status.toLowerCase()}">${incident.status}</span>
                    </div>
                    <div class="incident-id">
                        <small>ID: ${incident.alert_id.substring(0, 8)}...</small>
                    </div>
                </div>
                <div class="incident-description">${incident.description}</div>
                <div class="incident-metadata">
                    <div class="incident-details-row">
                        <span class="incident-user">👤 ${incident.user_name || incident.user_id || 'Unknown'}</span>
                        <span class="incident-ip">🌐 ${incident.ip_address || 'Unknown'}</span>
                        <span class="incident-time">🕒 ${new Date(incident.detected_at).toLocaleString()}</span>
                    </div>
                    ${incident.resolved_at ? `
                        <div class="incident-resolution-info">
                            <span class="incident-resolved">✅ Resolved: ${new Date(incident.resolved_at).toLocaleString()}</span>
                            ${incident.resolved_by ? `<span class="incident-resolver">👨‍💼 By: ${incident.resolved_by}</span>` : ''}
                        </div>
                    ` : ''}
                </div>
                ${isActive ? `
                    <div class="incident-actions">
                        <button class="btn btn-small btn-primary" onclick="app.resolveIncident('${incident.alert_id}')">
                            <i class="fas fa-check"></i> Resolve
                        </button>
                        <button class="btn btn-small btn-warning" onclick="app.markFalsePositive('${incident.alert_id}')">
                            <i class="fas fa-times"></i> False Positive
                        </button>
                        <button class="btn btn-small btn-secondary" onclick="app.viewIncidentDetails('${incident.alert_id}')">
                            <i class="fas fa-info-circle"></i> Details
                        </button>
                    </div>
                ` : `
                    <div class="incident-actions">
                        <button class="btn btn-small btn-secondary" onclick="app.viewIncidentDetails('${incident.alert_id}')">
                            <i class="fas fa-eye"></i> View Details
                        </button>
                        ${incident.false_positive ? `
                            <span class="incident-false-positive">
                                <i class="fas fa-flag"></i> Marked as False Positive
                            </span>
                        ` : ''}
                    </div>
                `}
            </div>
        `).join('');
    }

    displayNetworkAnalysis(data) {
        const container = document.getElementById('network-analysis-container');
        if (!container) return;
        
        container.innerHTML = `
            <div class="network-analysis-grid">
                <div class="analysis-card">
                    <h4>🚨 Suspicious IP Addresses</h4>
                    <div class="suspicious-ips">
                        ${data.suspicious_ips.map(ip => `
                            <div class="ip-item risk-${this.getRiskLevel(ip.max_risk_score)}">
                                <div class="ip-address">${ip.ip_address}</div>
                                <div class="ip-stats">
                                    <span>📊 ${ip.total_requests} requests</span>
                                    <span>👥 ${ip.unique_users} users</span>
                                    <span>❌ ${ip.failed_requests} failures</span>
                                    <span>⚠️ Risk: ${ip.max_risk_score}</span>
                                </div>
                            </div>
                        `).join('')}
                    </div>
                </div>
                
                <div class="analysis-card">
                    <h4>🔍 User Agent Analysis</h4>
                    <div class="user-agents">
                        ${data.user_agents.map(ua => `
                            <div class="ua-item">
                                <div class="ua-string">${ua.user_agent.substring(0, 80)}...</div>
                                <div class="ua-stats">
                                    <span>📊 ${ua.requests} requests</span>
                                    <span>🌐 ${ua.unique_ips} IPs</span>
                                    <span>⚠️ Max Risk: ${ua.max_risk}</span>
                                </div>
                            </div>
                        `).join('')}
                    </div>
                </div>
            </div>
        `;
    }

    // Helper methods for security incidents
    scrollToElement(elementId) {
        const element = document.getElementById(elementId);
        if (element) {
            element.scrollIntoView({ behavior: 'smooth' });
        }
    }

    viewIncidentDetails(alertId) {
        // For now, show an alert with the incident ID
        // In a full implementation, this would open a detailed modal
        this.showNotification(`Viewing details for incident: ${alertId}`, 'info');
        
        // TODO: Implement detailed incident view modal
        console.log('Viewing incident details for:', alertId);
    }

    showIncidentsTab(tabName) {
        // Remove active class from all tabs
        document.querySelectorAll('.incidents-tabs .tab-btn').forEach(btn => {
            btn.classList.remove('active');
        });
        
        // Add active class to clicked tab
        event.target.classList.add('active');
        
        // Hide all incident lists
        document.querySelectorAll('.incidents-list').forEach(list => {
            list.style.display = 'none';
        });
        
        // Show selected incident list
        const targetList = document.getElementById(`${tabName}-incidents`);
        if (targetList) {
            targetList.style.display = 'block';
        }
    }

    async resolveIncident(alertId) {
        const reason = prompt('Resolution notes (optional):');
        if (reason === null) return; // User cancelled
        
        try {
            const token = this.getAuthToken();
            const response = await fetch(`/api/security/incidents/${alertId}/resolve`, {
                method: 'POST',
                headers: {
                    'Authorization': `Bearer ${token}`,
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    resolution_notes: reason,
                    false_positive: false
                })
            });
            
            if (response.ok) {
                this.showNotification('✅ Security incident resolved', 'success', 3000);
                await this.loadSecurityIncidents();
                await this.loadSecurityDashboard();
            } else {
                this.showNotification('❌ Failed to resolve incident', 'error', 5000);
            }
        } catch (error) {
            console.error('Resolve incident error:', error);
            this.showNotification('❌ Error resolving incident', 'error', 5000);
        }
    }

    async markFalsePositive(alertId) {
        const reason = prompt('False positive reason:');
        if (!reason) return;
        
        try {
            const token = this.getAuthToken();
            const response = await fetch(`/api/security/incidents/${alertId}/resolve`, {
                method: 'POST',
                headers: {
                    'Authorization': `Bearer ${token}`,
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    resolution_notes: reason,
                    false_positive: true
                })
            });
            
            if (response.ok) {
                this.showNotification('✅ Marked as false positive', 'success', 3000);
                await this.loadSecurityIncidents();
                await this.loadSecurityDashboard();
            } else {
                this.showNotification('❌ Failed to mark as false positive', 'error', 5000);
            }
        } catch (error) {
            console.error('Mark false positive error:', error);
            this.showNotification('❌ Error marking false positive', 'error', 5000);
        }
    }

    showIncidentsTab(tab) {
        // Update tab buttons
        document.querySelectorAll('.tab-btn').forEach(btn => btn.classList.remove('active'));
        event.target.classList.add('active');
        
        // Show/hide content
        document.getElementById('active-incidents').style.display = tab === 'active' ? 'block' : 'none';
        document.getElementById('resolved-incidents').style.display = tab === 'resolved' ? 'block' : 'none';
    }

    getRiskLevel(score) {
        if (score >= 80) return 'critical';
        if (score >= 60) return 'high';
        if (score >= 40) return 'medium';
        return 'low';
    }

    displayAuditLogs(logs) {
        const auditContainer = document.getElementById('audit-logs');
        if (!auditContainer) {
            // Try advanced audit logs container
            const advancedContainer = document.getElementById('advanced-audit-logs');
            if (advancedContainer) {
                this.displayAdvancedAuditLogs(logs, null);
            }
            return;
        }
        
        if (logs.length === 0) {
            auditContainer.innerHTML = '<p class="no-data">No audit logs available.</p>';
            return;
        }
        
        auditContainer.innerHTML = logs.map(log => `
            <div class="audit-log-item">
                <div class="log-header">
                    <span class="log-action">${log.action}</span>
                    <span class="log-timestamp">${new Date(log.timestamp).toLocaleString()}</span>
                    ${log.threat_level ? `<span class="threat-level ${log.threat_level.toLowerCase()}">${log.threat_level}</span>` : ''}
                </div>
                <div class="log-details">
                    <p>${log.details}</p>
                    <small>
                        User: ${log.performed_by} | 
                        Success: ${log.success ? '✅' : '❌'}
                        ${log.risk_score ? ` | Risk: ${log.risk_score}/100` : ''}
                    </small>
                </div>
            </div>
        `).join('');
    }

    displaySecurityEvents(events) {
        const securityContainer = document.getElementById('security-events');
        if (!securityContainer) return;
        
        if (events.length === 0) {
            securityContainer.innerHTML = '<p class="no-data">No security events.</p>';
            return;
        }
        
        securityContainer.innerHTML = events.map(event => `
            <div class="security-event-item severity-${event.severity.toLowerCase()}">
                <div class="event-header">
                    <span class="event-type">${event.event_type}</span>
                    <span class="event-severity">${event.severity}</span>
                    <span class="event-timestamp">${new Date(event.timestamp).toLocaleString()}</span>
                </div>
                <div class="event-details">
                    <p>${event.description}</p>
                    <small>IP: ${event.client_ip || 'N/A'}</small>
                </div>
            </div>
        `).join('');
    }

    switchTab(tabName) {
        // Hide all tab contents
        document.querySelectorAll('.tab-content').forEach(content => {
            content.classList.remove('active');
        });
        
        // Remove active class from all buttons (handle both old and new class names)
        document.querySelectorAll('.tab-button, .nav-btn').forEach(button => {
            button.classList.remove('active');
        });
        
        // Show selected tab content
        const selectedContent = document.getElementById(`${tabName}-content`);
        if (selectedContent) {
            selectedContent.classList.add('active');
        }
        
        // Add active class to selected button
        const selectedButton = document.querySelector(`[data-tab="${tabName}"]`);
        if (selectedButton) {
            selectedButton.classList.add('active');
        }
    }

    hasPermission(permission) {
        return this.userPermissions.some(p => p.id === permission);
    }

    showNotification(message, type = 'info', duration = 5000) {
        const notification = document.createElement('div');
        notification.className = `notification notification-${type}`;
        notification.innerHTML = message; // Allow HTML for rich messages
        
        document.body.appendChild(notification);
        
        // Auto-remove after duration
        setTimeout(() => {
            notification.remove();
        }, duration);
    }

    formatFileSize(bytes) {
        if (bytes === 0) return '0 Bytes';
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }

    // Case Management Functions
    toggleCaseMenu(caseId) {
        const menu = document.getElementById(`menu-${caseId}`);
        if (menu) {
            const isVisible = menu.style.display !== 'none';
            
            // Hide all other menus
            document.querySelectorAll('.case-menu-dropdown').forEach(m => {
                m.style.display = 'none';
            });
            
            // Toggle current menu
            menu.style.display = isVisible ? 'none' : 'block';
        }
    }

    editCase(caseId) {
        const case_ = this.currentCases.find(c => c.case_id === caseId);
        if (!case_) return;
        
        // Create edit modal
        const modal = document.createElement('div');
        modal.className = 'modal';
        modal.innerHTML = `
            <div class="modal-content">
                <div class="modal-header">
                    <h2>✏️ Edit Case ${case_.case_number}</h2>
                    <button class="close-btn" onclick="this.parentElement.parentElement.parentElement.remove()">&times;</button>
                </div>
                <form id="edit-case-form">
                    <div class="form-group">
                        <label for="edit-case-title">Case Title *</label>
                        <input type="text" id="edit-case-title" name="title" value="${case_.case_title}" required>
                    </div>
                    <div class="form-group">
                        <label for="edit-case-type">Case Type *</label>
                        <select id="edit-case-type" name="type" required>
                            <option value="CYBERCRIME" ${case_.case_type === 'CYBERCRIME' ? 'selected' : ''}>Cybercrime</option>
                            <option value="FRAUD" ${case_.case_type === 'FRAUD' ? 'selected' : ''}>Online Fraud</option>
                            <option value="HARASSMENT" ${case_.case_type === 'HARASSMENT' ? 'selected' : ''}>Cyber Harassment</option>
                            <option value="IDENTITY_THEFT" ${case_.case_type === 'IDENTITY_THEFT' ? 'selected' : ''}>Identity Theft</option>
                            <option value="DATA_BREACH" ${case_.case_type === 'DATA_BREACH' ? 'selected' : ''}>Data Breach</option>
                            <option value="MALWARE" ${case_.case_type === 'MALWARE' ? 'selected' : ''}>Malware Attack</option>
                            <option value="PHISHING" ${case_.case_type === 'PHISHING' ? 'selected' : ''}>Phishing</option>
                            <option value="OTHER" ${case_.case_type === 'OTHER' ? 'selected' : ''}>Other</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label for="edit-case-description">Description</label>
                        <textarea id="edit-case-description" name="description" rows="3">${case_.case_description || ''}</textarea>
                    </div>
                    <div class="form-row">
                        <div class="form-group">
                            <label for="edit-case-priority">Priority</label>
                            <select id="edit-case-priority" name="priority">
                                <option value="LOW" ${case_.priority === 'LOW' ? 'selected' : ''}>Low</option>
                                <option value="MEDIUM" ${case_.priority === 'MEDIUM' ? 'selected' : ''}>Medium</option>
                                <option value="HIGH" ${case_.priority === 'HIGH' ? 'selected' : ''}>High</option>
                                <option value="CRITICAL" ${case_.priority === 'CRITICAL' ? 'selected' : ''}>Critical</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label for="edit-case-status">Status</label>
                            <select id="edit-case-status" name="status">
                                <option value="OPEN" ${case_.status === 'OPEN' ? 'selected' : ''}>Open</option>
                                <option value="IN_PROGRESS" ${case_.status === 'IN_PROGRESS' ? 'selected' : ''}>In Progress</option>
                                <option value="RESOLVED" ${case_.status === 'RESOLVED' ? 'selected' : ''}>Resolved</option>
                                <option value="CLOSED" ${case_.status === 'CLOSED' ? 'selected' : ''}>Closed</option>
                            </select>
                        </div>
                    </div>
                    <div class="form-group">
                        <label for="edit-case-location">Location</label>
                        <input type="text" id="edit-case-location" name="location" value="${case_.location || ''}">
                    </div>
                    <div class="form-actions">
                        <button type="button" class="btn btn-secondary" onclick="this.parentElement.parentElement.parentElement.parentElement.remove()">Cancel</button>
                        <button type="submit" class="btn btn-primary">Update Case</button>
                    </div>
                </form>
            </div>
        `;
        
        document.body.appendChild(modal);
        modal.style.display = 'block';
        
        // Add form submit handler
        const form = modal.querySelector('#edit-case-form');
        form.addEventListener('submit', async (e) => {
            e.preventDefault();
            await this.handleEditCase(caseId, e);
            modal.remove();
        });
    }

    async handleEditCase(caseId, e) {
        const formData = new FormData(e.target);
        const caseData = Object.fromEntries(formData);
        
        try {
            const token = this.getAuthToken();
            const response = await fetch(`/api/cases/${caseId}`, {
                method: 'PUT',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${token}`
                },
                body: JSON.stringify(caseData)
            });
            
            const result = await response.json();
            
            if (response.ok) {
                this.showNotification('Case updated successfully!', 'success');
                await this.loadCases();
            } else {
                this.showNotification(result.message || 'Failed to update case', 'error');
            }
        } catch (error) {
            console.error('Edit case error:', error);
            this.showNotification('Network error. Please try again.', 'error');
        }
    }

    assignCase(caseId) {
        // Placeholder for case assignment
        this.showNotification('Case assignment feature coming soon!', 'info');
    }

    async resolveCase(caseId) {
        if (confirm('Are you sure you want to mark this case as resolved?')) {
            await this.updateCaseStatus(caseId, 'RESOLVED');
        }
    }

    async closeCase(caseId) {
        if (confirm('Are you sure you want to close this case?')) {
            await this.updateCaseStatus(caseId, 'CLOSED');
        }
    }

    async updateCaseStatus(caseId, status) {
        try {
            const token = this.getAuthToken();
            const response = await fetch(`/api/cases/${caseId}`, {
                method: 'PUT',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${token}`
                },
                body: JSON.stringify({ status })
            });
            
            const result = await response.json();
            
            if (response.ok) {
                this.showNotification(`Case ${status.toLowerCase()} successfully!`, 'success');
                await this.loadCases();
            } else {
                this.showNotification(result.message || 'Failed to update case', 'error');
            }
        } catch (error) {
            console.error('Update case status error:', error);
            this.showNotification('Network error. Please try again.', 'error');
        }
    }

    duplicateCase(caseId) {
        const case_ = this.currentCases.find(c => c.case_id === caseId);
        if (!case_) return;
        
        // Fill the create case modal with existing case data
        this.createCaseModal();
        this.showCreateCaseModal();
        
        // Pre-fill the form
        setTimeout(() => {
            document.getElementById('case-title').value = `Copy of ${case_.case_title}`;
            document.getElementById('case-type').value = case_.case_type;
            document.getElementById('case-description').value = case_.case_description || '';
            document.getElementById('case-priority').value = case_.priority;
            document.getElementById('case-location').value = case_.location || '';
        }, 100);
    }

    viewCaseDetails(caseId) {
        const case_ = this.currentCases.find(c => c.case_id === caseId);
        if (!case_) return;
        
        // Create detailed case view modal
        const modal = document.createElement('div');
        modal.className = 'modal';
        modal.innerHTML = `
            <div class="modal-content modal-large">
                <div class="modal-header">
                    <h2>📋 Case Details - ${case_.case_number}</h2>
                    <button class="close-btn" onclick="this.parentElement.parentElement.parentElement.remove()">&times;</button>
                </div>
                <div class="case-details">
                    <div class="detail-section">
                        <h3>Basic Information</h3>
                        <div class="detail-grid">
                            <div class="detail-item">
                                <label>Case Number:</label>
                                <span>${case_.case_number}</span>
                            </div>
                            <div class="detail-item">
                                <label>Title:</label>
                                <span>${case_.case_title}</span>
                            </div>
                            <div class="detail-item">
                                <label>Type:</label>
                                <span>${case_.case_type}</span>
                            </div>
                            <div class="detail-item">
                                <label>Status:</label>
                                <span class="case-status status-${case_.status.toLowerCase()}">${case_.status}</span>
                            </div>
                            <div class="detail-item">
                                <label>Priority:</label>
                                <span class="case-priority priority-${case_.priority.toLowerCase()}">${case_.priority}</span>
                            </div>
                            <div class="detail-item">
                                <label>Location:</label>
                                <span>${case_.location || 'Not specified'}</span>
                            </div>
                        </div>
                    </div>
                    
                    <div class="detail-section">
                        <h3>Description</h3>
                        <p>${case_.case_description || 'No description provided'}</p>
                    </div>
                    
                    <div class="detail-section">
                        <h3>Timeline</h3>
                        <div class="detail-grid">
                            <div class="detail-item">
                                <label>Created:</label>
                                <span>${new Date(case_.created_at).toLocaleString()}</span>
                            </div>
                            <div class="detail-item">
                                <label>Last Updated:</label>
                                <span>${new Date(case_.updated_at).toLocaleString()}</span>
                            </div>
                            ${case_.incident_date ? `
                            <div class="detail-item">
                                <label>Incident Date:</label>
                                <span>${new Date(case_.incident_date).toLocaleString()}</span>
                            </div>
                            ` : ''}
                        </div>
                    </div>
                    
                    <div class="detail-section">
                        <h3>Case Management</h3>
                        <div class="case-actions">
                            <button class="btn btn-primary" onclick="app.editCase('${case_.case_id}')">
                                <i class="fas fa-edit"></i> Edit Case
                            </button>
                            <button class="btn btn-secondary" onclick="app.viewCaseEvidence('${case_.case_number}')">
                                <i class="fas fa-eye"></i> View Evidence
                            </button>
                            <button class="btn btn-success" onclick="app.selectCase('${case_.case_number}')">
                                <i class="fas fa-upload"></i> Upload Evidence
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        document.body.appendChild(modal);
        modal.style.display = 'block';
    }
}

// Global functions for backward compatibility
let app; // Will be initialized when the app loads

function showCreateCaseModal() {
    if (app) {
        app.showCreateCaseModal();
    } else {
        console.error('App not initialized yet');
    }
}

function loadCases() {
    if (app) {
        app.loadCases();
    } else {
        console.error('App not initialized yet');
    }
}

function loadAuditLogs() {
    if (app) {
        app.loadAuditLogs();
    } else {
        console.error('App not initialized yet');
    }
}

function clearForm() {
    document.getElementById('upload-form').reset();
    const fileUploadArea = document.getElementById('file-upload-area');
    fileUploadArea.classList.remove('has-file');
}

// ==================== SYSTEM ADMINISTRATION FUNCTIONS ====================

let currentAdminTab = 'dashboard';

function showAdminTab(tabName) {
    document.querySelectorAll('.admin-tab-content').forEach(tab => {
        tab.classList.remove('active');
    });
    document.querySelectorAll('.admin-tab-btn').forEach(btn => {
        btn.classList.remove('active');
    });
    document.getElementById(`admin-${tabName}`).classList.add('active');
    event.target.classList.add('active');
    
    switch(tabName) {
        case 'dashboard':
            refreshSystemStats();
            break;
        case 'users':
            refreshUserList();
            break;
        case 'config':
            loadSystemConfig();
            break;
    }
}

function refreshSystemStats() {
    const token = app.getAuthToken();
    fetch('/api/admin/system/stats', {
        headers: { 'Authorization': `Bearer ${token}` }
    })
    .then(response => response.json())
    .then(data => {
        if (data.error) {
            app.showNotification('Failed to load system statistics: ' + data.error, 'error');
            return;
        }
        displaySystemStats(data);
    })
    .catch(error => {
        console.error('Error loading system stats:', error);
        app.showNotification('Failed to load system statistics', 'error');
    });
}

function displaySystemStats(stats) {
    const container = document.getElementById('system-stats-grid');
    container.innerHTML = `
        <div class="stat-card">
            <div class="stat-icon"><i class="fas fa-users"></i></div>
            <div class="stat-info">
                <div class="stat-value">${stats.users.total}</div>
                <div class="stat-label">Total Users</div>
                <div class="stat-detail">${stats.users.active_7d} active this week</div>
            </div>
        </div>
        <div class="stat-card">
            <div class="stat-icon"><i class="fas fa-file-alt"></i></div>
            <div class="stat-info">
                <div class="stat-value">${stats.evidence.total}</div>
                <div class="stat-label">Total Evidence</div>
                <div class="stat-detail">${stats.evidence.verified} verified</div>
            </div>
        </div>
        <div class="stat-card">
            <div class="stat-icon"><i class="fas fa-link"></i></div>
            <div class="stat-info">
                <div class="stat-value">${stats.evidence.blockchain}</div>
                <div class="stat-label">Blockchain Stored</div>
                <div class="stat-detail">${stats.evidence.blockchain_rate}% on blockchain</div>
            </div>
        </div>
    `;
}

function refreshUserList() {
    const token = app.getAuthToken();
    fetch('/api/admin/users', {
        headers: { 'Authorization': `Bearer ${token}` }
    })
    .then(response => response.json())
    .then(data => {
        if (data.error) {
            app.showNotification('Failed to load users: ' + data.error, 'error');
            return;
        }
        displayUsersList(data);
    });
}

function displayUsersList(data) {
    const container = document.getElementById('users-list-container');
    container.innerHTML = `
        <div class="users-summary">
            <div class="summary-stats">
                <span class="stat-item">Total: ${data.total_users}</span>
                <span class="stat-item">Active: ${data.active_users}</span>
                <span class="stat-item">Locked: ${data.locked_users}</span>
            </div>
        </div>
        <div class="users-table-container">
            <table class="users-table">
                <thead>
                    <tr><th>User</th><th>Role</th><th>Status</th><th>Activity</th></tr>
                </thead>
                <tbody>
                    ${data.users.map(user => `
                        <tr class="user-row">
                            <td class="user-info">
                                <div class="user-name">${user.full_name || user.username}</div>
                                <div class="user-email">${user.email}</div>
                            </td>
                            <td><span class="role-badge">${user.role}</span></td>
                            <td><span class="status-badge ${user.account_locked ? 'locked' : 'active'}">
                                ${user.account_locked ? '🔒 Locked' : '✅ Active'}</span></td>
                            <td><div class="activity-status">${user.activity_status}</div></td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        </div>
    `;
}

function performMaintenance(operation) {
    if (!confirm(`Are you sure you want to perform: ${operation.replace('_', ' ')}?`)) return;
    
    const token = app.getAuthToken();
    fetch('/api/admin/system/maintenance', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({ operation: operation })
    })
    .then(response => response.json())
    .then(data => {
        const container = document.getElementById('maintenance-results');
        if (data.success) {
            container.innerHTML = `<div class="notification notification-success">
                <h4>✅ Maintenance Completed: ${data.operation}</h4>
                <ul>${data.details.map(d => `<li>${d}</li>`).join('')}</ul>
            </div>`;
            app.showNotification('Maintenance operation completed successfully', 'success');
        } else {
            container.innerHTML = `<div class="notification notification-error">
                <h4>❌ Maintenance Failed</h4>
            </div>`;
            app.showNotification('Maintenance operation failed', 'error');
        }
    });
}

function loadSystemConfig() {
    const token = app.getAuthToken();
    fetch('/api/admin/system/config', {
        headers: { 'Authorization': `Bearer ${token}` }
    })
    .then(response => response.json())
    .then(data => {
        if (data.error) {
            app.showNotification('Failed to load configuration: ' + data.error, 'error');
            return;
        }
        displaySystemConfig(data);
    });
}

function displaySystemConfig(config) {
    const container = document.getElementById('system-config-display');
    container.innerHTML = `
        <div class="config-sections">
            <div class="config-section">
                <h4>📊 Database Configuration</h4>
                <div class="config-items">
                    <div class="config-item">
                        <span class="config-label">Database Path:</span>
                        <span class="config-value">${config.database.path}</span>
                    </div>
                </div>
            </div>
            <div class="config-section">
                <h4>⛓️ Blockchain Configuration</h4>
                <div class="config-items">
                    <div class="config-item">
                        <span class="config-label">Connection Status:</span>
                        <span class="config-value">${config.blockchain.connected ? '✅ Connected' : '❌ Disconnected'}</span>
                    </div>
                </div>
            </div>
        </div>
    `;
}

function createSystemBackup() {
    if (!confirm('Create a system backup?')) return;
    
    const token = app.getAuthToken();
    fetch('/api/admin/system/backup', {
        method: 'POST',
        headers: { 'Authorization': `Bearer ${token}` }
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            app.showNotification(`Backup created: ${data.backup_name}`, 'success');
        } else {
            app.showNotification('Failed to create backup: ' + data.error, 'error');
        }
    });
}

function optimizeDatabase() {
    performMaintenance('optimize_database');
}

function viewSystemHealth() {
    fetch('/api/health')
    .then(response => response.json())
    .then(data => {
        const healthInfo = `
            <div class="notification notification-info">
                <h4>🏥 System Health Status</h4>
                <ul>
                    <li>Status: ${data.status}</li>
                    <li>Database: ${data.database_connected ? '✅ Connected' : '❌ Disconnected'}</li>
                    <li>Blockchain: ${data.blockchain_connected ? '✅ Connected' : '❌ Disconnected'}</li>
                    <li>Version: ${data.version}</li>
                </ul>
            </div>
        `;
        document.getElementById('maintenance-results').innerHTML = healthInfo;
    });
}

function sendPresetMessage(message) {
    document.getElementById('ai-chat-input').value = message;
    sendAIMessage();
}

// Initialize the app when DOM is loaded
document.addEventListener('DOMContentLoaded', function() {
    app = new EvidenceStorageApp();
});

// Handle token expiration
window.addEventListener('storage', (e) => {
    if ((e.key === 'token' || e.key === 'auth_token') && !e.newValue) {
        // Token was removed, redirect to login
        window.location.href = 'login.html';
    }
});

// ==================== CITIZEN CASE REQUEST FUNCTIONS ====================

function submitCaseRequest(e) {
    e.preventDefault();
    
    const formData = new FormData(e.target);
    const requestData = Object.fromEntries(formData.entries());
    
    const token = app.getAuthToken();
    const submitBtn = document.getElementById('submit-request-btn');
    submitBtn.disabled = true;
    submitBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Submitting...';
    
    fetch('/api/citizen/request-case', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify(requestData)
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            app.showNotification('Case request submitted successfully! Request ID: ' + data.request_id, 'success');
            clearRequestForm();
            loadMyRequests(); // Refresh the requests list
        } else {
            app.showNotification('Failed to submit request: ' + data.error, 'error');
        }
    })
    .catch(error => {
        console.error('Error submitting request:', error);
        app.showNotification('Failed to submit case request', 'error');
    })
    .finally(() => {
        submitBtn.disabled = false;
        submitBtn.innerHTML = '<i class="fas fa-paper-plane"></i> Submit Case Request';
    });
}

function clearRequestForm() {
    document.getElementById('case-request-form').reset();
}

function loadMyRequests() {
    const token = app.getAuthToken();
    fetch('/api/citizen/my-requests', {
        headers: { 'Authorization': `Bearer ${token}` }
    })
    .then(response => response.json())
    .then(data => {
        if (data.error) {
            app.showNotification('Failed to load requests: ' + data.error, 'error');
            return;
        }
        displayMyRequests(data.requests);
    })
    .catch(error => {
        console.error('Error loading requests:', error);
        app.showNotification('Failed to load your requests', 'error');
    });
}

function displayMyRequests(requests) {
    const container = document.getElementById('my-requests-container');
    
    if (!requests || requests.length === 0) {
        container.innerHTML = '<div class="no-data"><p>📄 No case requests found. Submit your first request above!</p></div>';
        return;
    }
    
    container.innerHTML = requests.map(request => `
        <div class="my-request-card">
            <div class="my-request-header">
                <div class="my-request-title">${request.case_title}</div>
                <span class="case-request-status ${request.request_status.toLowerCase()}">${request.request_status}</span>
            </div>
            
            <div class="my-request-info">
                <div class="my-request-info-item">
                    <i class="fas fa-tag"></i>
                    <span>${request.case_type}</span>
                </div>
                <div class="my-request-info-item">
                    <i class="fas fa-exclamation-triangle"></i>
                    <span class="case-request-priority ${request.priority.toLowerCase()}">${request.priority}</span>
                </div>
                <div class="my-request-info-item">
                    <i class="fas fa-clock"></i>
                    <span>${request.urgency_level}</span>
                </div>
                <div class="my-request-info-item">
                    <i class="fas fa-calendar"></i>
                    <span>Submitted: ${formatDate(request.submitted_at)}</span>
                </div>
            </div>
            
            <div class="case-request-description">
                ${request.case_description}
            </div>
            
            ${request.request_status === 'APPROVED' && request.approved_case_number ? `
                <div class="approved-case-info">
                    <h5><i class="fas fa-check-circle"></i> Case Approved</h5>
                    <p><strong>Case Number:</strong> ${request.approved_case_number}</p>
                    <p>Your request has been approved and a case has been created. You can now upload evidence using the case number above.</p>
                </div>
            ` : ''}
            
            ${request.request_status === 'REJECTED' ? `
                <div class="request-feedback">
                    <h5><i class="fas fa-times-circle"></i> Request Rejected</h5>
                    <p><strong>Reason:</strong> ${request.rejection_reason || 'No reason provided'}</p>
                    ${request.admin_comments ? `<p><strong>Comments:</strong> ${request.admin_comments}</p>` : ''}
                </div>
            ` : ''}
            
            ${request.admin_comments && request.request_status !== 'REJECTED' ? `
                <div class="request-feedback">
                    <h5><i class="fas fa-comment"></i> Admin Comments</h5>
                    <p>${request.admin_comments}</p>
                </div>
            ` : ''}
        </div>
    `).join('');
}

// ==================== ADMIN CASE REQUEST MANAGEMENT ====================

function loadCaseRequests() {
    const status = document.getElementById('request-status-filter').value;
    const token = app.getAuthToken();
    
    fetch(`/api/admin/case-requests?status=${status}`, {
        headers: { 'Authorization': `Bearer ${token}` }
    })
    .then(response => response.json())
    .then(data => {
        if (data.error) {
            app.showNotification('Failed to load case requests: ' + data.error, 'error');
            return;
        }
        displayCaseRequests(data.requests);
        updatePendingRequestsBadge(data.requests);
    })
    .catch(error => {
        console.error('Error loading case requests:', error);
        app.showNotification('Failed to load case requests', 'error');
    });
}

function displayCaseRequests(requests) {
    const container = document.getElementById('case-requests-container');
    
    if (!requests || requests.length === 0) {
        container.innerHTML = '<div class="no-data"><p>📄 No case requests found for the selected filter.</p></div>';
        return;
    }
    
    container.innerHTML = requests.map(request => `
        <div class="case-request-card">
            <div class="case-request-header">
                <div>
                    <div class="case-request-title">${request.case_title}</div>
                    <div class="case-request-meta">
                        <div class="case-request-meta-item">
                            <i class="fas fa-user"></i>
                            <span>${request.citizen_name} (${request.citizen_email})</span>
                        </div>
                        <div class="case-request-meta-item">
                            <i class="fas fa-calendar"></i>
                            <span>Submitted: ${formatDate(request.submitted_at)}</span>
                        </div>
                        <div class="case-request-meta-item">
                            <i class="fas fa-tag"></i>
                            <span>${request.case_type}</span>
                        </div>
                        <div class="case-request-meta-item">
                            <i class="fas fa-exclamation-triangle"></i>
                            <span class="case-request-priority ${request.priority.toLowerCase()}">${request.priority}</span>
                        </div>
                        <div class="case-request-meta-item">
                            <i class="fas fa-clock"></i>
                            <span>${request.urgency_level}</span>
                        </div>
                    </div>
                </div>
                <span class="case-request-status ${request.request_status.toLowerCase()}">${request.request_status}</span>
            </div>
            
            <div class="case-request-description">
                <strong>Description:</strong> ${request.case_description}
            </div>
            
            ${request.incident_date ? `
                <div class="case-request-meta-item">
                    <i class="fas fa-calendar-day"></i>
                    <span><strong>Incident Date:</strong> ${request.incident_date}</span>
                </div>
            ` : ''}
            
            ${request.location ? `
                <div class="case-request-meta-item">
                    <i class="fas fa-map-marker-alt"></i>
                    <span><strong>Location:</strong> ${request.location}</span>
                </div>
            ` : ''}
            
            ${request.evidence_description ? `
                <div class="case-request-description">
                    <strong>Evidence Description:</strong> ${request.evidence_description}
                </div>
            ` : ''}
            
            ${request.contact_phone || request.contact_email ? `
                <div class="case-request-meta">
                    ${request.contact_phone ? `
                        <div class="case-request-meta-item">
                            <i class="fas fa-phone"></i>
                            <span>${request.contact_phone}</span>
                        </div>
                    ` : ''}
                    ${request.contact_email ? `
                        <div class="case-request-meta-item">
                            <i class="fas fa-envelope"></i>
                            <span>${request.contact_email}</span>
                        </div>
                    ` : ''}
                </div>
            ` : ''}
            
            ${request.request_status === 'PENDING' ? `
                <div class="case-request-actions">
                    <button class="btn btn-success" onclick="approveRequest('${request.request_id}')">
                        <i class="fas fa-check"></i> Approve
                    </button>
                    <button class="btn btn-danger" onclick="rejectRequest('${request.request_id}')">
                        <i class="fas fa-times"></i> Reject
                    </button>
                </div>
            ` : ''}
            
            ${request.request_status === 'APPROVED' && request.approved_case_number ? `
                <div class="approved-case-info">
                    <h5><i class="fas fa-check-circle"></i> Approved</h5>
                    <p><strong>Case Number:</strong> ${request.approved_case_number}</p>
                    <p><strong>Reviewed by:</strong> ${request.reviewed_by_name}</p>
                    <p><strong>Approved on:</strong> ${formatDate(request.reviewed_at)}</p>
                    ${request.admin_comments ? `<p><strong>Comments:</strong> ${request.admin_comments}</p>` : ''}
                </div>
            ` : ''}
            
            ${request.request_status === 'REJECTED' ? `
                <div class="request-feedback">
                    <h5><i class="fas fa-times-circle"></i> Rejected</h5>
                    <p><strong>Reason:</strong> ${request.rejection_reason}</p>
                    <p><strong>Reviewed by:</strong> ${request.reviewed_by_name}</p>
                    <p><strong>Rejected on:</strong> ${formatDate(request.reviewed_at)}</p>
                    ${request.admin_comments ? `<p><strong>Comments:</strong> ${request.admin_comments}</p>` : ''}
                </div>
            ` : ''}
        </div>
    `).join('');
}

function updatePendingRequestsBadge(requests) {
    const pendingCount = requests.filter(req => req.request_status === 'PENDING').length;
    const badge = document.getElementById('pending-requests-badge');
    if (badge) {
        badge.textContent = pendingCount;
        badge.className = pendingCount > 0 ? 'badge badge-warning' : 'badge badge-success';
    }
}

function filterCaseRequests() {
    loadCaseRequests();
}

function approveRequest(requestId) {
    const adminComments = prompt('Enter approval comments (optional):');
    
    const token = app.getAuthToken();
    fetch(`/api/admin/case-requests/${requestId}/approve`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({
            admin_comments: adminComments || ''
        })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            app.showNotification(`Case request approved! Case number: ${data.case_number}`, 'success');
            loadCaseRequests();
            refreshSystemStats(); // Update admin stats
        } else {
            app.showNotification('Failed to approve request: ' + data.error, 'error');
        }
    })
    .catch(error => {
        console.error('Error approving request:', error);
        app.showNotification('Failed to approve case request', 'error');
    });
}

function rejectRequest(requestId) {
    const rejectionReason = prompt('Enter rejection reason (required):');
    if (!rejectionReason) {
        app.showNotification('Rejection reason is required', 'warning');
        return;
    }
    
    const adminComments = prompt('Enter additional comments (optional):');
    
    const token = app.getAuthToken();
    fetch(`/api/admin/case-requests/${requestId}/reject`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({
            rejection_reason: rejectionReason,
            admin_comments: adminComments || ''
        })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            app.showNotification('Case request rejected', 'success');
            loadCaseRequests();
            refreshSystemStats(); // Update admin stats
        } else {
            app.showNotification('Failed to reject request: ' + data.error, 'error');
        }
    })
    .catch(error => {
        console.error('Error rejecting request:', error);
        app.showNotification('Failed to reject case request', 'error');
    });
}

// ==================== ENHANCED ADMIN FUNCTIONS ====================

// Update the existing refreshSystemStats to include request statistics
function refreshSystemStats() {
    const token = app.getAuthToken();
    fetch('/api/admin/system/stats', {
        headers: { 'Authorization': `Bearer ${token}` }
    })
    .then(response => response.json())
    .then(data => {
        if (data.error) {
            app.showNotification('Failed to load system statistics: ' + data.error, 'error');
            return;
        }
        displaySystemStats(data);
        updatePendingRequestsBadge([{ request_status: 'PENDING' }].repeat(data.requests?.pending || 0));
    })
    .catch(error => {
        console.error('Error loading system stats:', error);
        app.showNotification('Failed to load system statistics', 'error');
    });
}

// Enhanced displaySystemStats to include request data
function displaySystemStats(stats) {
    const container = document.getElementById('system-stats-grid');
    container.innerHTML = `
        <div class="stat-card">
            <div class="stat-icon"><i class="fas fa-users"></i></div>
            <div class="stat-info">
                <div class="stat-value">${stats.users.total}</div>
                <div class="stat-label">Total Users</div>
                <div class="stat-detail">${stats.users.active_7d} active this week</div>
            </div>
        </div>
        <div class="stat-card">
            <div class="stat-icon"><i class="fas fa-file-alt"></i></div>
            <div class="stat-info">
                <div class="stat-value">${stats.evidence.total}</div>
                <div class="stat-label">Total Evidence</div>
                <div class="stat-detail">${stats.evidence.verified} verified</div>
            </div>
        </div>
        <div class="stat-card">
            <div class="stat-icon"><i class="fas fa-folder"></i></div>
            <div class="stat-info">
                <div class="stat-value">${stats.cases.total}</div>
                <div class="stat-label">Total Cases</div>
                <div class="stat-detail">${stats.cases.active} active</div>
            </div>
        </div>
        <div class="stat-card">
            <div class="stat-icon"><i class="fas fa-inbox"></i></div>
            <div class="stat-info">
                <div class="stat-value">${stats.requests?.total || 0}</div>
                <div class="stat-label">Case Requests</div>
                <div class="stat-detail">${stats.requests?.pending || 0} pending</div>
            </div>
        </div>
        <div class="stat-card">
            <div class="stat-icon"><i class="fas fa-link"></i></div>
            <div class="stat-info">
                <div class="stat-value">${stats.evidence.blockchain}</div>
                <div class="stat-label">Blockchain Stored</div>
                <div class="stat-detail">${stats.evidence.blockchain_rate}% on blockchain</div>
            </div>
        </div>
        <div class="stat-card">
            <div class="stat-icon"><i class="fas fa-shield-alt"></i></div>
            <div class="stat-info">
                <div class="stat-value">${stats.security.active_threats}</div>
                <div class="stat-label">Active Threats</div>
                <div class="stat-detail">${stats.security.high_risk_24h} high risk today</div>
            </div>
        </div>
    `;
}

// ==================== UTILITY FUNCTIONS ====================

function formatDate(dateString) {
    if (!dateString) return 'N/A';
    try {
        return new Date(dateString).toLocaleDateString('en-US', {
            year: 'numeric',
            month: 'short',
            day: 'numeric',
            hour: '2-digit',
            minute: '2-digit'
        });
    } catch {
        return dateString;
    }
}

// ==================== EVENT LISTENERS ====================

// Set up event listeners when DOM is ready
document.addEventListener('DOMContentLoaded', function() {
    // Case request form submission
    const caseRequestForm = document.getElementById('case-request-form');
    if (caseRequestForm) {
        caseRequestForm.addEventListener('submit', submitCaseRequest);
    }
    
    // Load initial data when tabs are opened
    document.addEventListener('click', function(e) {
        if (e.target.matches('[data-tab="citizen-requests"]')) {
            setTimeout(() => {
                loadMyRequests();
            }, 100);
        }
        
        if (e.target.matches('[data-tab="system-admin"]')) {
            setTimeout(() => {
                refreshSystemStats();
                loadCaseRequests();
            }, 100);
        }
    });
});

// Debug function to check auth status
window.debugAuth = function() {
    if (app) {
        console.log('=== Authentication Debug Info ===');
        console.log('Current user:', app.currentUser);
        console.log('User permissions:', app.userPermissions);
        console.log('Auth token:', app.getAuthToken() ? 'Present' : 'Missing');
        console.log('Local storage token:', localStorage.getItem('token'));
        console.log('Local storage auth_token:', localStorage.getItem('auth_token'));
        console.log('Session storage token:', sessionStorage.getItem('token'));
        console.log('Session storage auth_token:', sessionStorage.getItem('auth_token'));
        console.log('=== End Debug Info ===');
    } else {
        console.log('App not initialized yet');
    }
}; 