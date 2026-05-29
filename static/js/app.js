/**
 * سُلالة - وحدة التحكم وإدارة الحالة للتطبيق
 * Sulalah - SPA Controller and State Manager
 */

// --- SECURITY: XSS PREVENTION ---
/**
 * Escape HTML to prevent XSS attacks
 * @param {string} text - Raw text to escape
 * @returns {string} Escaped text safe for innerHTML
 */
function escapeHtml(text) {
    if (!text) return "";
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
}

/**
 * Escape HTML shortcut alias
 */
const h = escapeHtml;

document.addEventListener("DOMContentLoaded", () => {
    // --- GLOBAL STATE ---
    const state = {
        token: localStorage.getItem("token"),
        user: null,
        trees: [],
        activeTreeId: null,
        activeTreeGraph: null,
        activePersonId: null,
        renderer: null,
        theme: localStorage.getItem("theme") || "light"
    };

    // --- DOM ELEMENTS ---
    const themeToggleBtn = document.getElementById("theme-toggle-btn");
    const userProfileSection = document.getElementById("user-profile-section");
    const loginNavBtn = document.getElementById("login-nav-btn");
    const registerNavBtn = document.getElementById("register-nav-btn");
    const treeList = document.getElementById("tree-list");
    const activeTreeName = document.getElementById("active-tree-name");
    const activeTreePrivacy = document.getElementById("active-tree-privacy");
    const addRootMemberBtn = document.getElementById("add-root-member-btn");
    const createTreeBtn = document.getElementById("create-tree-btn");
    
    // Stats & Toolbar Box
    const treeToolbar = document.getElementById("tree-toolbar");
    const treeStatsBox = document.getElementById("tree-stats-box");
    const searchBox = document.getElementById("search-box");
    const statMembersCount = document.getElementById("stat-members-count");
    const statMalesCount = document.getElementById("stat-males-count");
    const statFemalesCount = document.getElementById("stat-females-count");
    const statAvgAge = document.getElementById("stat-avg-age");
    const topTribesList = document.getElementById("top-tribes-list");

    // Modals
    const authModal = document.getElementById("auth-modal");
    const createTreeModal = document.getElementById("create-tree-modal");
    const addPersonModal = document.getElementById("add-person-modal");
    const profileModal = document.getElementById("profile-modal");
    const qualityModal = document.getElementById("quality-modal");
    const timelineModal = document.getElementById("timeline-modal");
    const timelineBtn = document.getElementById("timeline-btn");

    // Family Map elements
    const mapModal = document.getElementById("map-modal");
    const mapBtn = document.getElementById("map-btn");
    const mapFilterFamily = document.getElementById("map-filter-family");
    const mapFilterTribe = document.getElementById("map-filter-tribe");
    const mapFilterRelation = document.getElementById("map-filter-relation");


    // Forms
    const loginForm = document.getElementById("login-form");
    const registerForm = document.getElementById("register-form");
    const createTreeForm = document.getElementById("create-tree-form");
    const addPersonForm = document.getElementById("add-person-form");

    // --- THEME INITIALIZATION ---
    document.body.className = state.theme === "dark" ? "dark-mode" : "light-mode";
    themeToggleBtn.querySelector("i").className = state.theme === "dark" ? "fa-solid fa-sun" : "fa-solid fa-moon";

    themeToggleBtn.addEventListener("click", () => {
        state.theme = state.theme === "light" ? "dark" : "light";
        localStorage.setItem("theme", state.theme);
        document.body.className = state.theme === "dark" ? "dark-mode" : "light-mode";
        themeToggleBtn.querySelector("i").className = state.theme === "dark" ? "fa-solid fa-sun" : "fa-solid fa-moon";
    });

    // --- MODAL UTILITIES ---
    const openModal = (modal) => {
        modal.classList.add("active");
    };

    const closeModal = (modal) => {
        modal.classList.remove("active");
    };

    document.querySelectorAll(".close-btn").forEach(btn => {
        btn.addEventListener("click", (e) => {
            closeModal(e.target.closest(".modal"));
        });
    });

    window.addEventListener("click", (e) => {
        if (e.target.classList.contains("modal")) {
            closeModal(e.target);
        }
    });

    // Auth modal tabs
    document.querySelectorAll(".auth-tab").forEach(tab => {
        tab.addEventListener("click", (e) => {
            document.querySelectorAll(".auth-tab").forEach(t => t.classList.remove("active"));
            document.querySelectorAll(".auth-form").forEach(f => f.classList.remove("active"));
            
            tab.classList.add("active");
            document.getElementById(tab.dataset.target).classList.add("active");
        });
    });

    // Profile Tabs
    document.querySelectorAll(".profile-tab").forEach(tab => {
        tab.addEventListener("click", () => {
            document.querySelectorAll(".profile-tab").forEach(t => t.classList.remove("active"));
            document.querySelectorAll(".profile-tab-content").forEach(c => c.classList.remove("active"));
            
            tab.classList.add("active");
            document.getElementById(tab.dataset.tab).classList.add("active");
        });
    });

    // --- BASE API UTILS ---
    const buildHeaders = (customHeaders) => {
        const h = {};
        if (state.token) {
            h["Authorization"] = `Bearer ${state.token}`;
        }
        // Only set Content-Type if not provided and not a FormData body scenario
        // The caller can override or omit Content-Type by passing custom headers
        Object.assign(h, customHeaders || {});
        return h;
    };

    const fetchAPI = async (url, options = {}) => {
        try {
            const isFormData = options.body instanceof FormData;
            const customHeaders = options.headers || {};
            
            // Build headers: add auth token, and Content-Type only for non-FormData
            const h = buildHeaders(customHeaders);
            if (!isFormData && !h["Content-Type"]) {
                h["Content-Type"] = "application/json";
            }
            // For FormData, remove Content-Type so the browser sets it with the boundary
            if (isFormData) {
                delete h["Content-Type"];
            }
            options.headers = h;
            
            const res = await fetch(url, options);
            if (res.status === 401) {
                // Token expired
                logout();
                throw new Error("انتهت صلاحية الجلسة، الرجاء إعادة تسجيل الدخول");
            }
            const data = await res.json();
            if (!res.ok) {
                throw new Error(data.detail || "حدث خطأ ما في الخادم");
            }
            return data;
        } catch (err) {
            alert(err.message);
            throw err;
        }
    };

    /**
     * Sanitize HTML to prevent XSS attacks
     * @param {string} str - Input string
     * @returns {string} - Sanitized string safe for innerHTML
     */
    const escapeHtml = (str) => {
        if (!str) return "";
        const div = document.createElement("div");
        div.textContent = str;
        return div.innerHTML;
    };

    /**
     * Escape HTML special characters for attribute values
     * @param {string} str - Input string
     * @returns {string} - Escaped string for attributes
     */
    const escapeAttr = (str) => {
        if (!str) return "";
        return str.replace(/"/g, "&quot;").replace(/'/g, "&#39;");
    };

    // --- AUTH ACTIONS ---
    const updateAuthUI = () => {
        if (state.user) {
            userProfileSection.innerHTML = `
                <div class="user-profile-info">
                    <span class="user-name-span">مرحباً، <strong>${escapeHtml(state.user.name)}</strong></span>
                    <button id="logout-btn" class="btn btn-secondary btn-sm"><i class="fa-solid fa-sign-out-alt"></i> خروج</button>
                </div>
            `;
            document.getElementById("logout-btn").addEventListener("click", logout);
            loadTrees();
        } else {
            userProfileSection.innerHTML = `
                <button id="login-nav-btn" class="btn btn-secondary btn-sm">تسجيل الدخول</button>
                <button id="register-nav-btn" class="btn btn-primary btn-sm">حساب جديد</button>
            `;
            document.getElementById("login-nav-btn").addEventListener("click", () => {
                document.querySelector('[data-target="login-form"]').click();
                openModal(authModal);
            });
            document.getElementById("register-nav-btn").addEventListener("click", () => {
                document.querySelector('[data-target="register-form"]').click();
                openModal(authModal);
            });
            treeList.innerHTML = `<li class="placeholder-text">الرجاء تسجيل الدخول أولاً</li>`;
            
            // Clear layout
            treeToolbar.classList.add("hidden");
            treeStatsBox.classList.add("hidden");
            searchBox.classList.add("hidden");
            if (state.renderer) {
                state.renderer.initViewport();
                state.renderer.renderEmptyPlaceholder();
            }
        }
    };

    const loadMe = async () => {
        if (!state.token) {
            updateAuthUI();
            return;
        }
        try {
            state.user = await fetchAPI("/api/auth/me");
            updateAuthUI();
        } catch (err) {
            logout();
        }
    };

    const logout = () => {
        localStorage.removeItem("token");
        state.token = null;
        state.user = null;
        state.activeTreeId = null;
        state.activeTreeGraph = null;
        updateAuthUI();
    };

    loginForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const email = document.getElementById("login-email").value;
        const password = document.getElementById("login-password").value;
        
        try {
            // OAuth2 standard uses urlencoded form
            const body = new URLSearchParams();
            body.append("username", email);
            body.append("password", password);

            const res = await fetch("/api/auth/login", {
                method: "POST",
                headers: { "Content-Type": "application/x-www-form-urlencoded" },
                body: body
            });
            const data = await res.json();
            if (!res.ok) throw new Error(data.detail || "البريد الإلكتروني أو كلمة المرور غير صحيحة");
            
            localStorage.setItem("token", data.access_token);
            state.token = data.access_token;
            
            closeModal(authModal);
            loginForm.reset();
            await loadMe();
        } catch (err) {
            alert(err.message);
        }
    });

    registerForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const name = document.getElementById("reg-name").value;
        const email = document.getElementById("reg-email").value;
        const password = document.getElementById("reg-password").value;

        try {
            await fetchAPI("/api/auth/register", {
                method: "POST",
                body: JSON.stringify({ name, email, password })
            });

            // Automatically login after successful registration
            const body = new URLSearchParams();
            body.append("username", email);
            body.append("password", password);

            const loginRes = await fetch("/api/auth/login", {
                method: "POST",
                headers: { "Content-Type": "application/x-www-form-urlencoded" },
                body: body
            });
            const loginData = await loginRes.json();
            
            if (!loginRes.ok) {
                throw new Error(loginData.detail || "فشل تسجيل الدخول التلقائي بعد إنشاء الحساب");
            }
            
            localStorage.setItem("token", loginData.access_token);
            state.token = loginData.access_token;

            closeModal(authModal);
            registerForm.reset();
            await loadMe();
        } catch (err) {
            if (err.message && !err.message.includes("fetchAPI")) {
                alert(err.message);
            }
        }
    });

    // --- TREES ACTIONS ---
    const loadTrees = async () => {
        try {
            state.trees = await fetchAPI("/api/trees/");
            treeList.innerHTML = "";
            if (state.trees.length === 0) {
                treeList.innerHTML = `<li class="placeholder-text">لا توجد أشجار عائلة منشأة</li>`;
                return;
            }
            state.trees.forEach(t => {
                const li = document.createElement("li");
                li.className = t.id === state.activeTreeId ? "active" : "";
                li.innerHTML = `<span>${escapeHtml(t.name)}</span> <i class="fa-solid fa-chevron-left"></i>`;
                li.addEventListener("click", () => selectTree(t.id));
                treeList.appendChild(li);
            });
        } catch (err) {
            console.error("Failed to load trees:", err);
        }
    };

    createTreeBtn.addEventListener("click", () => {
        if (!state.user) {
            alert("الرجاء تسجيل الدخول أولاً لإنشاء شجرة عائلة");
            return;
        }
        openModal(createTreeModal);
    });

    createTreeForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const name = document.getElementById("tree-name-input").value;
        const privacy = document.getElementById("tree-privacy-input").value;

        try {
            const newTree = await fetchAPI("/api/trees/", {
                method: "POST",
                body: JSON.stringify({ name, privacy })
            });
            closeModal(createTreeModal);
            createTreeForm.reset();
            await loadTrees();
            selectTree(newTree.id);
        } catch (err) {
            console.error("Failed to create tree:", err);
        }
    });

    const selectTree = async (treeId) => {
        state.activeTreeId = treeId;
        
        // Mark list active
        document.querySelectorAll("#tree-list li").forEach((li, idx) => {
            if (state.trees[idx] && state.trees[idx].id === treeId) {
                li.classList.add("active");
            } else {
                li.classList.remove("active");
            }
        });

        const activeTree = state.trees.find(t => t.id === treeId);
        if (!activeTree) return;

        activeTreeName.textContent = activeTree.name;
        activeTreePrivacy.textContent = activeTree.privacy === "public" ? "عامة" : "خاصة";
        activeTreePrivacy.className = `badge ${activeTree.privacy === "public" ? "badge-primary" : "btn-secondary"}`;

        treeToolbar.classList.remove("hidden");
        treeStatsBox.classList.remove("hidden");
        searchBox.classList.remove("hidden");

        await drawTree();
    };

    const drawTree = async () => {
        if (!state.activeTreeId) return;
        try {
            const graph = await fetchAPI(`/api/trees/${state.activeTreeId}/graph`);
            state.activeTreeGraph = graph;
            
            // Draw
            state.renderer.draw(graph);

            // Toggle adding root btn if tree is empty
            if (graph.nodes.length > 0) {
                addRootMemberBtn.classList.add("hidden");
            } else {
                addRootMemberBtn.classList.remove("hidden");
            }

            // Fetch and update Advanced Stats
            try {
                const stats = await fetchAPI(`/api/trees/${state.activeTreeId}/stats`);
                statMembersCount.textContent = stats.total_people;
                statMalesCount.textContent = stats.males;
                statFemalesCount.textContent = stats.females;
                statAvgAge.textContent = stats.average_age > 0 ? stats.average_age + " سنة" : "-";
                
                topTribesList.innerHTML = "";
                if (stats.top_tribes.length > 0) {
                    stats.top_tribes.forEach(t => {
                        topTribesList.innerHTML += `<li><span>${t.name}</span> <span class="badge">${t.count}</span></li>`;
                    });
                } else {
                    topTribesList.innerHTML = `<li class="placeholder-text">لا توجد بيانات للقبائل</li>`;
                }
            } catch (err) {
                console.error("Failed to fetch tree stats", err);
            }

            // Populate search list
            renderSearchResults("");
        } catch (err) {
            console.error("Failed to draw tree:", err);
        }
    };

    // --- PERSON ACTIONS ---
    addRootMemberBtn.addEventListener("click", () => {
        addPersonForm.reset();
        document.getElementById("add-person-title").textContent = "إضافة الفرد الأول (الأساسي)";
        addPersonForm.dataset.mode = "root";
        openModal(addPersonModal);
    });

    addPersonForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const first_name = document.getElementById("p-first-name").value;
        const last_name = document.getElementById("p-last-name").value;
        const gender = document.getElementById("p-gender").value;
        const birth_date = document.getElementById("p-birth-date").value || null;
        const birth_place = document.getElementById("p-birth-place").value || null;
        const death_date = document.getElementById("p-death-date").value || null;
        const death_place = document.getElementById("p-death-place").value || null;
        const occupation = document.getElementById("p-occupation").value || null;
        const biography = document.getElementById("p-biography").value || null;
        const tribe = document.getElementById("p-tribe").value || null;
        const clan = document.getElementById("p-clan").value || null;
        const big_family = document.getElementById("p-big-family").value || null;
        const small_family = document.getElementById("p-small-family").value || null;
        const marital_status = document.getElementById("p-marital-status").value || null;
        const spouses_names = document.getElementById("p-spouses-names").value || null;
        const father_name = document.getElementById("p-father-name").value || null;
        const mother_name = document.getElementById("p-mother-name").value || null;

        const body = { 
            first_name, last_name, gender, birth_date, birth_place, 
            death_date, death_place, occupation, biography, 
            tribe, clan, big_family, small_family,
            marital_status, spouses_names, father_name, mother_name
        };

        const mode = addPersonForm.dataset.mode;
        
        try {
            if (mode === "root") {
                // Add first person
                await fetchAPI(`/api/people/${state.activeTreeId}`, {
                    method: "POST",
                    body: JSON.stringify(body)
                });
            } else if (mode === "relation") {
                // Add person and automatically create relationship
                const newPerson = await fetchAPI(`/api/people/${state.activeTreeId}`, {
                    method: "POST",
                    body: JSON.stringify(body)
                });

                const sourceId = addPersonForm.dataset.sourceId;
                const relType = addPersonForm.dataset.relationType;

                let p1_id, p2_id, type;
                if (relType === "spouse") {
                    p1_id = sourceId;
                    p2_id = newPerson.id;
                    type = "spouse";
                } else if (relType === "parent") {
                    // sourceId is parent, newPerson is child
                    p1_id = sourceId;
                    p2_id = newPerson.id;
                    type = "parent";
                } else if (relType === "child") {
                    // newPerson is parent, sourceId is child
                    p1_id = newPerson.id;
                    p2_id = sourceId;
                    type = "parent";
                }

                await fetchAPI(`/api/relationships/`, {
                    method: "POST",
                    body: JSON.stringify({ person1_id: p1_id, person2_id: p2_id, relationship_type: type })
                });
            } else if (mode === "edit") {
                const editId = addPersonForm.dataset.editId;
                await fetchAPI(`/api/people/${editId}`, {
                    method: "PUT",
                    body: JSON.stringify(body)
                });
            }

            closeModal(addPersonModal);
            addPersonForm.reset();
            await drawTree();
            
            // If editing, reopen details modal
            if (mode === "edit") {
                showPersonDetails(addPersonForm.dataset.editId);
            }
        } catch (err) {
            console.error("Failed to save person:", err);
        }
    });

    const showPersonDetails = async (personId) => {
        state.activePersonId = personId;
        try {
            const p = await fetchAPI(`/api/people/${personId}`);
            
            // Populate profile header
            const defaultAvatar = p.gender === "female" ? "/static/img/default-avatar-female.png" : "/static/img/default-avatar-male.png";
            document.getElementById("profile-avatar").src = p.avatar || defaultAvatar;
            document.getElementById("profile-full-name").textContent = `${p.first_name} ${p.last_name}`;
            
            const genderBadge = document.getElementById("profile-gender-badge");
            genderBadge.textContent = p.gender === "male" ? "ذكر" : "أنثى";
            genderBadge.className = `badge ${p.gender === "male" ? "badge-primary" : "btn-danger"}`;
            
            const birth = p.birth_date || "؟";
            const death = p.death_date || "حاضر";
            document.getElementById("profile-life-span").textContent = `${birth} - ${death}`;

            // Populate Bio tab
            document.getElementById("info-occupation").textContent = p.occupation || "غير مسجل";
            document.getElementById("info-birth-place").textContent = p.birth_place || "غير مسجل";
            if (p.death_date) {
                document.getElementById("info-death-place-wrapper").classList.remove("hidden");
                document.getElementById("info-death-place").textContent = p.death_place || "غير مسجل";
            } else {
                document.getElementById("info-death-place-wrapper").classList.add("hidden");
            }
            document.getElementById("info-tribe").textContent = p.tribe || "غير مسجل";
            document.getElementById("info-clan").textContent = p.clan || "غير مسجل";
            document.getElementById("info-big-family").textContent = p.big_family || "غير مسجل";
            document.getElementById("info-small-family").textContent = p.small_family || "غير مسجل";
            
            const translateMaritalStatus = (status) => {
                if (status === "single") return p.gender === "female" ? "عزباء" : "أعزب";
                if (status === "married") return p.gender === "female" ? "متزوجة" : "متزوج";
                if (status === "divorced") return p.gender === "female" ? "مطلقة" : "مطلق";
                if (status === "widowed") return p.gender === "female" ? "أرملة" : "أرمل";
                return status || "غير مسجل";
            };
            document.getElementById("info-marital-status").textContent = translateMaritalStatus(p.marital_status);
            document.getElementById("info-spouses-names").textContent = p.spouses_names || "غير مسجل";
            document.getElementById("info-father-name").textContent = p.father_name || "غير مسجل";
            document.getElementById("info-mother-name").textContent = p.mother_name || "غير مسجل";

            document.getElementById("info-biography").textContent = p.biography || "لا توجد قصص أو نبذة مسجلة لهذا الفرد حتى الآن.";

            // Reset tabs to default
            document.querySelector('[data-tab="tab-bio"]').click();

            // Setup profile action listeners
            document.getElementById("edit-person-btn").onclick = () => {
                closeModal(profileModal);
                openEditPerson(p);
            };

            // Add new spouse click
            document.getElementById("add-new-spouse-btn").onclick = () => {
                closeModal(profileModal);
                addPersonForm.reset();
                document.getElementById("add-person-title").textContent = `إضافة زوج/زوجة لـ: ${p.first_name}`;
                addPersonForm.dataset.mode = "relation";
                addPersonForm.dataset.sourceId = p.id;
                addPersonForm.dataset.relationType = "spouse";
                // Pre-populate opposite gender
                document.getElementById("p-gender").value = p.gender === "male" ? "female" : "male";
                openModal(addPersonModal);
            };

            // Add new child click
            document.getElementById("add-new-child-btn").onclick = () => {
                closeModal(profileModal);
                addPersonForm.reset();
                document.getElementById("add-person-title").textContent = `إضافة ابن/ابنة لـ: ${p.first_name}`;
                addPersonForm.dataset.mode = "relation";
                addPersonForm.dataset.sourceId = p.id;
                addPersonForm.dataset.relationType = "parent";
                openModal(addPersonModal);
            };

            // Add new parent click
            document.getElementById("add-new-parent-btn").onclick = () => {
                closeModal(profileModal);
                addPersonForm.reset();
                document.getElementById("add-person-title").textContent = `إضافة والد/والدة لـ: ${p.first_name}`;
                addPersonForm.dataset.mode = "relation";
                addPersonForm.dataset.sourceId = p.id;
                addPersonForm.dataset.relationType = "child";
                openModal(addPersonModal);
            };

            // Add auto-link click
            document.getElementById("auto-link-relations-btn").onclick = async () => {
                if (!state.activeTreeId) return;
                
                const btn = document.getElementById("auto-link-relations-btn");
                const origHTML = btn.innerHTML;
                btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> جاري الربط في الخادم...`;
                btn.disabled = true;
                
                try {
                    const response = await fetchAPI(`/api/trees/${state.activeTreeId}/auto-link`, {
                        method: "POST"
                    });
                    
                    if (response.linked_count > 0) {
                        alert(`🎉 ${response.message}`);
                        closeModal(profileModal);
                        await drawTree();
                    } else {
                        alert("ℹ️ لم يتم العثور على أي علاقات قرابة جديدة مطابقة لأسماء الوالدين أو الأزواج المدونة في الشجرة.");
                    }
                } catch (err) {
                    console.error("Auto-linking error:", err);
                    alert("⚠️ حدث خطأ أثناء محاولة الربط التلقائي للعلاقات.");
                } finally {
                    btn.innerHTML = origHTML;
                    btn.disabled = false;
                }
            };

            document.getElementById("delete-person-btn").onclick = async () => {
                if (confirm("هل أنت متأكد من حذف هذا الشخص نهائياً؟ سيتم حذف جميع صلاته ومستنداته أيضاً.")) {
                    try {
                        await fetchAPI(`/api/people/${p.id}`, { method: "DELETE" });
                        closeModal(profileModal);
                        await drawTree();
                    } catch (err) {
                        console.error("Failed to delete person:", err);
                    }
                }
            };

            const printReportBtn = document.getElementById("print-family-report-btn");
            if (printReportBtn) {
                printReportBtn.onclick = () => {
                    const token = state.token ? `?token=${state.token}` : ''; // If using token in URL or handle via fetch Blob
                    // Because it's a file download, it's easier to fetch it as blob then trigger download
                    printReportBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> جاري التوليد...';
                    printReportBtn.disabled = true;
                    
                    fetch(`/api/trees/${state.activeTreeId}/person/${p.id}/report`, {
                        headers: buildHeaders()
                    })
                    .then(res => {
                        if (!res.ok) throw new Error("فشل توليد التقرير");
                        return res.blob();
                    })
                    .then(blob => {
                        const url = window.URL.createObjectURL(blob);
                        const a = document.createElement("a");
                        a.href = url;
                        a.download = `Family_Report_${p.first_name}_${p.last_name}.pdf`;
                        document.body.appendChild(a);
                        a.click();
                        a.remove();
                        window.URL.revokeObjectURL(url);
                    })
                    .catch(err => alert(err.message))
                    .finally(() => {
                        printReportBtn.innerHTML = '<i class="fa-solid fa-file-pdf"></i> تقرير العائلة';
                        printReportBtn.disabled = false;
                    });
                };
            }

            // Setup Gallery & Media uploads
            loadGallery(p.id);
            setupGalleryUpload(p.id);

            // Setup direct relationships tab
            loadRelationshipsTab(p.id);

            // Highlight focused node on SVG
            state.renderer.highlightNode(p.id);

            openModal(profileModal);
        } catch (err) {
            console.error("Failed to load person details:", err);
        }
    };

    const openEditPerson = (p) => {
        document.getElementById("add-person-title").textContent = `تعديل بيانات: ${p.first_name}`;
        addPersonForm.dataset.mode = "edit";
        addPersonForm.dataset.editId = p.id;
        
        document.getElementById("p-first-name").value = p.first_name;
        document.getElementById("p-last-name").value = p.last_name;
        document.getElementById("p-gender").value = p.gender;
        document.getElementById("p-birth-date").value = p.birth_date || "";
        document.getElementById("p-birth-place").value = p.birth_place || "";
        document.getElementById("p-death-date").value = p.death_date || "";
        document.getElementById("p-death-place").value = p.death_place || "";
        document.getElementById("p-occupation").value = p.occupation || "";
        document.getElementById("p-biography").value = p.biography || "";
        document.getElementById("p-tribe").value = p.tribe || "";
        document.getElementById("p-clan").value = p.clan || "";
        document.getElementById("p-big-family").value = p.big_family || "";
        document.getElementById("p-small-family").value = p.small_family || "";
        document.getElementById("p-marital-status").value = p.marital_status || "";
        document.getElementById("p-spouses-names").value = p.spouses_names || "";
        document.getElementById("p-father-name").value = p.father_name || "";
        document.getElementById("p-mother-name").value = p.mother_name || "";

        openModal(addPersonModal);
    };

    // --- AVATAR UPLOAD ---
    const changeAvatarBtn = document.getElementById("change-avatar-btn");
    const avatarFileInput = document.getElementById("avatar-file-input");

    changeAvatarBtn.addEventListener("click", () => {
        avatarFileInput.click();
    });

    avatarFileInput.addEventListener("change", async () => {
        if (avatarFileInput.files.length === 0) return;
        const file = avatarFileInput.files[0];
        const formData = new FormData();
        formData.append("file", file);

        try {
            const updatedPerson = await fetchAPI(`/api/people/${state.activePersonId}/avatar`, {
                method: "POST",
                body: formData
            });
            document.getElementById("profile-avatar").src = updatedPerson.avatar;
            await drawTree();
        } catch (err) {}
    });

    // --- GALLERY ACTIONS ---
    const loadGallery = async (personId) => {
        const grid = document.getElementById("media-gallery-grid");
        grid.innerHTML = `<p class="placeholder-text">جاري تحميل المعرض...</p>`;
        try {
            const media = await fetchAPI(`/api/media/${personId}`);
            grid.innerHTML = "";
            if (media.length === 0) {
                grid.innerHTML = `<p class="placeholder-text">لا توجد وسائط أو وثائق مرفقة لهذا الفرد</p>`;
                return;
            }
            media.forEach(m => {
                const card = document.createElement("div");
                card.className = "media-card";
                
                let thumbHTML = "";
                if (m.media_type === "image") {
                    thumbHTML = `<img src="${escapeAttr(m.file_url)}" class="media-thumb" alt="${escapeHtml(m.title)}">`;
                } else {
                    thumbHTML = `<i class="fa-solid fa-file-pdf media-icon"></i>`;
                }

                card.innerHTML = `
                    <div class="media-thumbnail-wrapper">${thumbHTML}</div>
                    <p title="${escapeAttr(m.title)}">${escapeHtml(m.title)}</p>
                    <div class="media-card-actions" style="position: absolute; top: 5px; right: 5px; display: flex; gap: 4px; z-index: 10;">
                        ${m.media_type === 'image' && !m.title.includes('مُرممة') ? `<button class="media-enhance-btn" title="ترميم وتحسين بالذكاء الاصطناعي أوفلاين" style="background: var(--primary-color); border: none; color: white; width: 24px; height: 24px; border-radius: 50%; display: inline-flex; align-items: center; justify-content: center; cursor: pointer; font-size: 10px; transition: transform 0.2s;"><i class="fa-solid fa-wand-magic-sparkles"></i></button>` : ""}
                        <button class="media-ocr-btn" title="استخراج النص بالذكاء الاصطناعي (OCR)" style="background: linear-gradient(135deg,#8e44ad,#3498db); border: none; color: white; width: 24px; height: 24px; border-radius: 50%; display: inline-flex; align-items: center; justify-content: center; cursor: pointer; font-size: 10px; transition: transform 0.2s;"><i class="fa-solid fa-file-lines"></i></button>
                        <button class="media-delete-btn" title="حذف الملف" style="background: #E74C3C; border: none; color: white; width: 24px; height: 24px; border-radius: 50%; display: inline-flex; align-items: center; justify-content: center; cursor: pointer; font-size: 10px; transition: transform 0.2s;"><i class="fa-solid fa-times"></i></button>
                    </div>
                `;

                // Open file in new tab on click
                card.addEventListener("click", (e) => {
                    if (e.target.closest(".media-delete-btn") || e.target.closest(".media-enhance-btn") || e.target.closest(".media-ocr-btn")) return;
                    window.open(m.file_url, "_blank");
                });

                // Enhance image file
                const enhanceBtn = card.querySelector(".media-enhance-btn");
                if (enhanceBtn) {
                    enhanceBtn.addEventListener("click", async (e) => {
                        e.stopPropagation();
                        enhanceBtn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i>`;
                        enhanceBtn.disabled = true;
                        try {
                            await fetchAPI(`/api/media/${m.id}/enhance`, { method: "POST" });
                            loadGallery(personId);
                        } catch (err) {
                            console.error("Failed to enhance media:", err);
                            alert("حدث خطأ أثناء محاولة ترميم الصورة بالذكاء الاصطناعي.");
                            loadGallery(personId);
                        }
                    });
                }

                // OCR: Extract text from media
                card.querySelector(".media-ocr-btn").addEventListener("click", async (e) => {
                    e.stopPropagation();
                    openOcrModal(m.id);
                });

                // Delete file
                card.querySelector(".media-delete-btn").addEventListener("click", async (e) => {
                    e.stopPropagation();
                    if (confirm("هل تريد بالتأكيد حذف هذا الملف؟")) {
                        try {
                            await fetchAPI(`/api/media/${m.id}`, { method: "DELETE" });
                            loadGallery(personId);
                        } catch (err) {
                            console.error("Failed to delete media:", err);
                        }
                    }
                });

                grid.appendChild(card);
            });
        } catch (err) {
            console.error("Failed to load gallery:", err);
        }
    };

    // --- OCR MODAL ---
    const ocrModal = document.getElementById("ocr-modal");

    const openOcrModal = async (mediaId) => {
        // Reset state
        const spinner    = document.getElementById("ocr-spinner");
        const wrapper    = document.getElementById("ocr-text-wrapper");
        const emptyState = document.getElementById("ocr-empty-state");
        const statsRow   = document.getElementById("ocr-stats-row");
        const output     = document.getElementById("ocr-text-output");

        spinner.style.display    = "block";
        wrapper.classList.add("hidden");
        emptyState.classList.add("hidden");
        statsRow.classList.add("hidden");

        openModal(ocrModal);

        try {
            const result = await fetchAPI(`/api/media/${mediaId}/ocr`, { method: "POST" });

            spinner.style.display = "none";

            // Language badge
            const langBadge = document.getElementById("ocr-badge-lang");
            langBadge.textContent = result.language === "ara+eng"
                ? "🌐 عربي + إنجليزي"
                : result.language === "ara"
                ? "🔤 عربي"
                : "🔤 إنجليزي";

            // Confidence badge
            const confBadge = document.getElementById("ocr-badge-confidence");
            const conf = result.confidence;
            if (conf >= 80) {
                confBadge.style.background = "#27ae60";
                confBadge.style.color = "white";
                confBadge.textContent = `✅ دقة عالية: ${conf}%`;
            } else if (conf >= 50) {
                confBadge.style.background = "#f39c12";
                confBadge.style.color = "white";
                confBadge.textContent = `⚠️ دقة متوسطة: ${conf}%`;
            } else if (conf >= 0) {
                confBadge.style.background = "#e74c3c";
                confBadge.style.color = "white";
                confBadge.textContent = `❌ دقة منخفضة: ${conf}%`;
            } else {
                confBadge.textContent = "";
            }

            // Word count
            document.getElementById("ocr-badge-words").textContent = `📝 ${result.word_count} كلمة`;
            statsRow.classList.remove("hidden");

            if (result.has_text && result.extracted_text) {
                output.value = result.extracted_text;
                wrapper.classList.remove("hidden");
            } else {
                emptyState.classList.remove("hidden");
            }

            // Store mediaId for save-to-bio
            ocrModal.dataset.mediaId = mediaId;

        } catch (err) {
            spinner.style.display = "none";
            console.error("OCR error:", err);
            const msg = err?.message || "حدث خطأ غير متوقع.";
            emptyState.querySelector("p").textContent = `⚠️ ${msg}`;
            emptyState.classList.remove("hidden");
        }
    };

    // Copy OCR text to clipboard
    document.getElementById("ocr-copy-btn").addEventListener("click", () => {
        const text = document.getElementById("ocr-text-output").value;
        if (!text) return;
        navigator.clipboard.writeText(text).then(() => {
            const btn = document.getElementById("ocr-copy-btn");
            const orig = btn.innerHTML;
            btn.innerHTML = `<i class="fa-solid fa-check"></i> تم النسخ!`;
            btn.style.background = "#27ae60";
            btn.style.color = "white";
            setTimeout(() => { btn.innerHTML = orig; btn.style.background = ""; btn.style.color = ""; }, 2000);
        });
    });

    // Save OCR text to person biography
    document.getElementById("ocr-save-bio-btn").addEventListener("click", async () => {
        const text = document.getElementById("ocr-text-output").value;
        if (!text || !state.activePersonId) return;

        const btn = document.getElementById("ocr-save-bio-btn");
        const orig = btn.innerHTML;
        btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> جاري الحفظ...`;
        btn.disabled = true;

        try {
            // Fetch current person to get existing bio
            const person = await fetchAPI(`/api/people/${state.activePersonId}`);
            const existingBio = person.biography || "";
            const separator = existingBio ? "\n\n--- نص مستخرج من وثيقة (OCR) ---\n" : "--- نص مستخرج من وثيقة (OCR) ---\n";
            const newBio = existingBio + separator + text;

            await fetchAPI(`/api/people/${state.activePersonId}`, {
                method: "PUT",
                body: JSON.stringify({ biography: newBio })
            });

            btn.innerHTML = `<i class="fa-solid fa-check"></i> تم الحفظ في السيرة!`;
            btn.style.background = "#27ae60";
            btn.style.color = "white";
            setTimeout(() => {
                btn.innerHTML = orig;
                btn.style.background = "";
                btn.style.color = "";
                btn.disabled = false;
            }, 2500);
        } catch (err) {
            console.error("Save bio error:", err);
            btn.innerHTML = orig;
            btn.disabled = false;
            alert("حدث خطأ أثناء حفظ النص في السيرة الذاتية.");
        }
    });

    const setupGalleryUpload = (personId) => {

        const addBtn = document.getElementById("add-media-btn");
        const uploadForm = document.getElementById("upload-media-form");
        const cancelBtn = document.getElementById("cancel-media-upload-btn");

        addBtn.onclick = () => {
            uploadForm.classList.toggle("hidden");
        };

        cancelBtn.onclick = () => {
            uploadForm.classList.add("hidden");
            uploadForm.reset();
        };

        uploadForm.onsubmit = async (e) => {
            e.preventDefault();
            const fileInput = document.getElementById("media-file-input");
            const typeInput = document.getElementById("media-type-select").value;
            const titleInput = document.getElementById("media-title-input").value;

            if (fileInput.files.length === 0) return;

            const formData = new FormData();
            formData.append("file", fileInput.files[0]);
            formData.append("media_type", typeInput);
            formData.append("title", titleInput);

            try {
                await fetchAPI(`/api/media/${personId}`, {
                    method: "POST",
                    body: formData
                });
                uploadForm.classList.add("hidden");
                uploadForm.reset();
                loadGallery(personId);
            } catch (err) {}
        };
    };

    // --- RELATIONSHIPS TAB ACTIONS ---
    const loadRelationshipsTab = async (personId) => {
        const tbody = document.getElementById("relations-list-table-body");
        tbody.innerHTML = `<tr><td colspan="3" class="placeholder-text">جاري تحميل العلاقات...</td></tr>`;
        
        try {
            const graph = state.activeTreeGraph;
            const p = graph.nodes.find(n => n.id === personId);
            
            // Get relationships involving personId
            const rels = graph.edges.filter(e => e.source === personId || e.target === personId);
            
            tbody.innerHTML = "";
            if (rels.length === 0) {
                tbody.innerHTML = `<tr><td colspan="3" class="placeholder-text">لا توجد علاقات مباشرة مضافة لهذا الشخص</td></tr>`;
            } else {
                rels.forEach(r => {
                    const otherId = r.source === personId ? r.target : r.source;
                    const otherPerson = graph.nodes.find(n => n.id === otherId);
                    if (!otherPerson) return;

                    let relName = "";
                    if (r.type === "spouse") {
                        relName = otherPerson.gender === "male" ? "زوج" : "زوجة";
                    } else if (r.type === "parent") {
                        if (r.source === personId) {
                            relName = otherPerson.gender === "male" ? "ابن" : "ابنة";
                        } else {
                            relName = p.gender === "male" ? "أب" : "أم";
                        }
                    }

                    const tr = document.createElement("tr");
                    tr.innerHTML = `
                        <td><strong>${otherPerson.first_name} ${otherPerson.last_name}</strong></td>
                        <td><span class="badge badge-primary">${relName}</span></td>
                        <td><button class="btn btn-danger btn-sm delete-rel-btn" data-id="${r.id}"><i class="fa-solid fa-link-slash"></i> فك الرابط</button></td>
                    `;

                    tr.querySelector(".delete-rel-btn").addEventListener("click", async () => {
                        if (confirm("هل تريد فك هذا الرابط العائلي؟")) {
                            try {
                                await fetchAPI(`/api/relationships/${r.id}`, { method: "DELETE" });
                                await drawTree();
                                loadRelationshipsTab(personId);
                            } catch (err) {}
                        }
                    });

                    tbody.appendChild(tr);
                });
            }

            // Setup Add Relation form select list
            const relTargetSelect = document.getElementById("rel-target-select");
            const calcTargetSelect = document.getElementById("calc-target-select");
            
            relTargetSelect.innerHTML = '<option value="">اختر شخصاً...</option>';
            calcTargetSelect.innerHTML = '<option value="">اختر شخصاً...</option>';

            const otherPeople = graph.nodes.filter(n => n.id !== personId);
            otherPeople.forEach(op => {
                const opt = `<option value="${op.id}">${op.first_name} ${op.last_name}</option>`;
                relTargetSelect.innerHTML += opt;
                calcTargetSelect.innerHTML += opt;
            });

            setupCreateRelation(personId);
            setupRelationCalculator(personId);
        } catch (err) {}
    };

    const setupCreateRelation = (personId) => {
        const addBtn = document.getElementById("add-relation-btn");
        const relForm = document.getElementById("create-relation-form");
        const cancelBtn = document.getElementById("cancel-relation-btn");

        addBtn.onclick = () => {
            relForm.classList.toggle("hidden");
        };

        cancelBtn.onclick = () => {
            relForm.classList.add("hidden");
            relForm.reset();
        };

        relForm.onsubmit = async (e) => {
            e.preventDefault();
            const targetId = parseInt(document.getElementById("rel-target-select").value);
            const relType = document.getElementById("rel-type-select").value;

            if (!targetId) return;

            let p1, p2, type;
            if (relType === "spouse") {
                p1 = personId;
                p2 = targetId;
                type = "spouse";
            } else if (relType === "parent") {
                // personId is parent of targetId
                p1 = personId;
                p2 = targetId;
                type = "parent";
            } else if (relType === "child") {
                // targetId is parent of personId
                p1 = targetId;
                p2 = personId;
                type = "parent";
            }

            try {
                await fetchAPI(`/api/relationships/`, {
                    method: "POST",
                    body: JSON.stringify({ person1_id: p1, person2_id: p2, relationship_type: type })
                });
                relForm.classList.add("hidden");
                relForm.reset();
                await drawTree();
                loadRelationshipsTab(personId);
            } catch (err) {}
        };
    };

    const setupRelationCalculator = (personId) => {
        const calcBtn = document.getElementById("calculate-relation-btn");
        const select = document.getElementById("calc-target-select");
        const resultBox = document.getElementById("calc-result");
        const resultText = document.getElementById("calc-result-text");

        resultBox.classList.add("hidden");

        calcBtn.onclick = async () => {
            const targetId = select.value;
            if (!targetId) return;

            try {
                const res = await fetchAPI(`/api/relationships/calculate?p1_id=${personId}&p2_id=${targetId}`);
                resultText.textContent = res.path_arabic;
                resultBox.classList.remove("hidden");
            } catch (err) {}
        };
    };

    // Close profile resets focused node style
    profileModal.querySelector(".close-btn").addEventListener("click", () => {
        state.renderer.highlightNode(null);
    });

    // --- SEARCH ACTIONS ---
    const searchInput = document.getElementById("member-search-input");
    const searchResultsList = document.getElementById("search-results-list");
    let searchTimer = null;

    searchInput.addEventListener("input", () => {
        window.clearTimeout(searchTimer);
        const query = searchInput.value;
        renderSearchResults(query);
        searchTimer = window.setTimeout(() => {
            renderSearchResults(query, { preferServer: true });
        }, 300);
    });

    // Server-side search for large trees (uses new API)
    const serverSideSearch = async (query, filters = {}) => {
        if (!state.activeTreeId) return [];
        let url = `/api/trees/${state.activeTreeId}/people/search?q=${encodeURIComponent(query)}`;
        if (filters.gender) url += `&gender=${filters.gender}`;
        if (filters.tribe) url += `&tribe=${encodeURIComponent(filters.tribe)}`;
        if (filters.clan) url += `&clan=${encodeURIComponent(filters.clan)}`;
        if (filters.family) url += `&family=${encodeURIComponent(filters.family)}`;
        
        try {
            const data = await fetchAPI(url);
            return data.results || [];
        } catch (err) {
            console.error("Search error:", err);
            return [];
        }
    };

    const renderSearchResults = async (query, options = {}) => {
        searchResultsList.innerHTML = "";
        if (!state.activeTreeGraph) return;

        const normalizedQuery = query.trim().toLowerCase();
        let filtered = state.activeTreeGraph.nodes;
        
        // Apply local filtering first if no server preferred
        if (normalizedQuery.length > 0) {
            filtered = filtered.filter(n => {
                const fullName = `${n.first_name} ${n.last_name}`.toLowerCase();
                const occupation = (n.occupation || "").toLowerCase();
                return fullName.includes(normalizedQuery) || occupation.includes(normalizedQuery);
            });
        }

        // Always use server side if we have advanced filters
        if (options.preferServer || options.filters) {
            const serverResults = await serverSideSearch(query, options.filters || {});
            filtered = serverResults;
        }

        if (filtered.length === 0) {
            searchResultsList.innerHTML = `<li class="placeholder-text">لا توجد نتائج بحث</li>`;
            return;
        }

        filtered.forEach(n => {
            const li = document.createElement("li");
            const defaultAvatar = n.gender === "female" ? "/static/img/default-avatar-female.png" : "/static/img/default-avatar-male.png";
            
            li.innerHTML = `
                <img src="${escapeAttr(n.avatar || defaultAvatar)}" class="search-avatar" alt="Avatar">
                <span>${escapeHtml(n.first_name)} ${escapeHtml(n.last_name)}</span>
            `;

            li.addEventListener("click", () => {
                showPersonDetails(n.id);
            });

            searchResultsList.appendChild(li);
        });
    };

    // Advanced Filters event
    const applyFiltersBtn = document.getElementById("apply-filters-btn");
    if (applyFiltersBtn) {
        applyFiltersBtn.addEventListener("click", () => {
            const filters = {
                tribe: document.getElementById("filter-tribe").value,
                clan: document.getElementById("filter-clan").value,
                family: document.getElementById("filter-family").value
            };
            const query = searchInput.value;
            renderSearchResults(query, { filters: filters });
        });
    }

    // --- TREE QUALITY ACTIONS ---
    const qualityLabels = {
        error: "أخطاء",
        warning: "تنبيهات",
        info: "ملاحظات"
    };

    const severityOrder = { error: 1, warning: 2, info: 3 };

    const renderQualityReport = (report) => {
        const summaryBox = document.getElementById("quality-summary");
        const listBox = document.getElementById("quality-list");
        const summary = report.summary || {};

        summaryBox.innerHTML = ["error", "warning", "info"].map(severity => `
            <div class="quality-counter">
                <strong>${summary[severity] || 0}</strong>
                <span>${qualityLabels[severity]}</span>
            </div>
        `).join("");

        const issues = [...(report.issues || [])].sort((a, b) => {
            return (severityOrder[a.severity] || 9) - (severityOrder[b.severity] || 9);
        });

        if (issues.length === 0) {
            listBox.innerHTML = `<p class="placeholder-text">لا توجد مشاكل جودة ظاهرة في هذه الشجرة</p>`;
            return;
        }

        listBox.innerHTML = "";
        issues.forEach(issue => {
            const item = document.createElement("div");
            item.className = "quality-issue";
            item.innerHTML = `
                <span class="quality-severity ${escapeAttr(issue.severity)}">${qualityLabels[issue.severity] || issue.severity}</span>
                <span class="quality-message">${escapeHtml(issue.message)}</span>
                ${issue.person_id ? `<button class="btn btn-secondary btn-sm quality-open-person" data-id="${issue.person_id}">عرض الشخص</button>` : `<span></span>`}
            `;
            const openBtn = item.querySelector(".quality-open-person");
            if (openBtn) {
                openBtn.addEventListener("click", () => {
                    closeModal(qualityModal);
                    showPersonDetails(parseInt(openBtn.dataset.id));
                });
            }
            listBox.appendChild(item);
        });
    };

    document.getElementById("quality-check-btn").addEventListener("click", async () => {
        if (!state.activeTreeId) return;
        const summaryBox = document.getElementById("quality-summary");
        const listBox = document.getElementById("quality-list");
        summaryBox.innerHTML = "";
        listBox.innerHTML = `<p class="placeholder-text">جاري فحص جودة البيانات...</p>`;
        openModal(qualityModal);

        try {
            const report = await fetchAPI(`/api/trees/${state.activeTreeId}/quality`);
            renderQualityReport(report);
        } catch (err) {
            listBox.innerHTML = `<p class="placeholder-text">تعذر إكمال فحص جودة البيانات</p>`;
        }
    });

    // --- CHRONOLOGICAL TIMELINE ACTIONS ---
    const timelineEventsContainer = document.getElementById("timeline-events-container");
    const timelineFilterType = document.getElementById("timeline-filter-type");
    const timelineFilterFamily = document.getElementById("timeline-filter-family");

    // Helper to extract year from date string
    const extractYear = (dateStr) => {
        if (!dateStr) return null;
        const match = dateStr.match(/\d{3,4}/);
        return match ? parseInt(match[0]) : null;
    };

    const renderTimeline = () => {
        if (!state.activeTreeGraph || !state.activeTreeGraph.nodes) {
            timelineEventsContainer.innerHTML = `<p class="placeholder-text">لا توجد بيانات متاحة لعرض الخط الزمني</p>`;
            return;
        }

        const nodes = state.activeTreeGraph.nodes;
        const selectedType = timelineFilterType.value;
        const selectedFamily = timelineFilterFamily.value;

        // 1. Build events list
        let events = [];
        nodes.forEach(n => {
            const birthYear = extractYear(n.birth_date);
            const deathYear = extractYear(n.death_date);

            if (birthYear !== null) {
                events.push({
                    year: birthYear,
                    type: "birth",
                    person: n,
                    title: `ولادة ${n.first_name} ${n.last_name}`,
                    desc: `ولادة العضو الموقر في مسقط رأسه (${n.birth_place || "غير مسجل"})، المهنة: ${n.occupation || "غير مسجلة"}.`,
                    subinfo: [
                        n.tribe ? `القبيلة: ${n.tribe}` : null,
                        n.clan ? `العرش: ${n.clan}` : null,
                        n.big_family ? `العائلة الكبيرة: ${n.big_family}` : null
                    ].filter(Boolean).join(" | ")
                });
            }

            if (deathYear !== null) {
                events.push({
                    year: deathYear,
                    type: "death",
                    person: n,
                    title: `وفاة ${n.first_name} ${n.last_name}`,
                    desc: `انتقل إلى جوار ربه العضو الموقر في (${n.death_place || "غير مسجل"}) بعد مسيرة حياة مباركة.`,
                    subinfo: [
                        n.tribe ? `القبيلة: ${n.tribe}` : null,
                        n.clan ? `العرش: ${n.clan}` : null,
                        n.big_family ? `العائلة الكبيرة: ${n.big_family}` : null
                    ].filter(Boolean).join(" | ")
                });
            }
        });

        // 2. Sort events chronologically
        events.sort((a, b) => {
            if (a.year !== b.year) return a.year - b.year;
            // birth before death for same year
            if (a.type === "birth" && b.type === "death") return -1;
            if (a.type === "death" && b.type === "birth") return 1;
            return 0;
        });

        // 3. Filter events
        const filteredEvents = events.filter(ev => {
            // Filter by type
            if (selectedType === "birth" && ev.type !== "birth") return false;
            if (selectedType === "death" && ev.type !== "death") return false;
            if (selectedType === "milestone") return false;

            // Filter by big family
            if (selectedFamily !== "all" && ev.person.big_family !== selectedFamily) return false;

            return true;
        });

        // 4. Render
        if (filteredEvents.length === 0) {
            timelineEventsContainer.innerHTML = `<p class="placeholder-text">لا توجد أحداث مطابقة للتصفية المختارة</p>`;
            return;
        }

        timelineEventsContainer.innerHTML = "";
        filteredEvents.forEach(ev => {
            const item = document.createElement("div");
            item.className = `timeline-event-item ${ev.type}`;
            
            const iconClass = ev.type === "birth" ? "fa-solid fa-baby" : "fa-solid fa-dove";
            
            item.innerHTML = `
                <div class="timeline-event-node" title="${ev.type === 'birth' ? 'ولادة' : 'وفاة'}">
                    <i class="${iconClass}"></i>
                </div>
                <div class="timeline-event-card">
                    <div class="timeline-event-year">${ev.year}</div>
                    <div class="timeline-event-details">
                        <div class="timeline-event-title">${escapeHtml(ev.title)}</div>
                        <div class="timeline-event-desc">${escapeHtml(ev.desc)}</div>
                        ${ev.subinfo ? `<div class="timeline-event-subinfo">${escapeHtml(ev.subinfo)}</div>` : ""}
                        <button class="btn btn-secondary btn-sm timeline-show-btn" style="margin-top: 8px; width: fit-content;" data-id="${ev.person.id}">عرض الملف</button>
                    </div>
                </div>
            `;

            const showBtn = item.querySelector(".timeline-show-btn");
            showBtn.addEventListener("click", () => {
                closeModal(timelineModal);
                showPersonDetails(parseInt(showBtn.dataset.id));
            });

            timelineEventsContainer.appendChild(item);
        });
    };

    // Populate Big Family Filter dropdown
    const populateTimelineFilters = () => {
        if (!state.activeTreeGraph || !state.activeTreeGraph.nodes) return;
        
        const nodes = state.activeTreeGraph.nodes;
        
        // Get unique big families
        const families = [...new Set(nodes.map(n => n.big_family).filter(Boolean))].sort();

        timelineFilterFamily.innerHTML = `<option value="all">كل العوائل</option>`;
        families.forEach(fam => {
            const opt = document.createElement("option");
            opt.value = fam;
            opt.textContent = fam;
            timelineFilterFamily.appendChild(opt);
        });
    };

    timelineBtn.addEventListener("click", () => {
        if (!state.activeTreeId) return;
        populateTimelineFilters();
        timelineFilterType.value = "all";
        timelineFilterFamily.value = "all";
        renderTimeline();
        openModal(timelineModal);
    });

    timelineFilterType.addEventListener("change", renderTimeline);
    timelineFilterFamily.addEventListener("change", renderTimeline);

    // ==================== OFFLINE FAMILY MAP CONTROLLER ====================
    let leafletMap = null;
    let mapMarkersLayer = null;
    let mapPathsLayer = null;
    let worldGeoJSONLayer = null;

    // Offline local geocoding dictionary mapping common Arab & global locations to coordinates
    const offlineGeocodeDict = {
        // Algeria
        "الجزائر": { lat: 36.7538, lng: 3.0588 },
        "وهران": { lat: 35.6971, lng: -0.6308 },
        "قسنطينة": { lat: 36.3650, lng: 6.6147 },
        "سطيف": { lat: 36.1911, lng: 5.4137 },
        "تلمسان": { lat: 34.8783, lng: -1.3150 },
        "عنابة": { lat: 36.9000, lng: 7.7667 },
        "بليدة": { lat: 36.4700, lng: 2.8300 },
        "بشار": { lat: 31.6167, lng: -2.2167 },
        "ورقلة": { lat: 31.9500, lng: 5.3167 },
        
        // Saudi Arabia
        "الرياض": { lat: 24.7136, lng: 46.6753 },
        "جدة": { lat: 21.5433, lng: 39.1728 },
        "مكة": { lat: 21.3891, lng: 39.8579 },
        "المدينة": { lat: 24.4672, lng: 39.6111 },
        "الدمام": { lat: 26.4207, lng: 50.0888 },
        "الطائف": { lat: 21.2854, lng: 40.4258 },
        "تبوك": { lat: 28.3998, lng: 36.5683 },
        "أبها": { lat: 18.2164, lng: 42.5053 },
        "القصيم": { lat: 26.3260, lng: 43.9750 },
        "حائل": { lat: 27.5219, lng: 41.6961 },
        
        // Egypt
        "القاهرة": { lat: 30.0444, lng: 31.2357 },
        "الإسكندرية": { lat: 31.2001, lng: 29.9187 },
        "الجيزة": { lat: 30.0131, lng: 31.2089 },
        "أسوان": { lat: 24.0889, lng: 32.8998 },
        "الأقصر": { lat: 25.6872, lng: 32.6396 },
        "المنصورة": { lat: 31.0414, lng: 31.3785 },
        "الفيوم": { lat: 29.3084, lng: 30.8428 },
        
        // Syria
        "دمشق": { lat: 33.5138, lng: 36.2765 },
        "حلب": { lat: 36.2021, lng: 37.1343 },
        "حمص": { lat: 34.7324, lng: 36.7137 },
        "حماة": { lat: 35.1318, lng: 36.7578 },
        "اللاذقية": { lat: 35.5312, lng: 35.7921 },
        
        // Iraq
        "بغداد": { lat: 33.3152, lng: 44.3661 },
        "البصرة": { lat: 30.5081, lng: 47.7835 },
        "الموصل": { lat: 36.3400, lng: 43.1300 },
        "أربيل": { lat: 36.1901, lng: 44.0089 },
        "النجف": { lat: 32.0250, lng: 44.3460 },
        
        // Jordan
        "عمان": { lat: 31.9454, lng: 35.9284 },
        "إربد": { lat: 32.5510, lng: 35.8490 },
        "الزرقاء": { lat: 32.0608, lng: 36.0942 },
        "العقبة": { lat: 29.5267, lng: 35.0078 },
        
        // Palestine
        "القدس": { lat: 31.7683, lng: 35.2137 },
        "غزة": { lat: 31.5017, lng: 34.4668 },
        "نابلس": { lat: 32.2211, lng: 35.2621 },
        "رام الله": { lat: 31.9029, lng: 35.2062 },
        "يافا": { lat: 32.0554, lng: 34.7531 },
        "حيفا": { lat: 32.7940, lng: 34.9896 },
        
        // Lebanon
        "بيروت": { lat: 33.8938, lng: 35.5018 },
        "طرابلس": { lat: 34.4367, lng: 35.8497 },
        "صيدا": { lat: 33.5631, lng: 35.3689 },
        
        // Gulf countries
        "دبي": { lat: 25.2048, lng: 55.2708 },
        "أبوظبي": { lat: 24.4539, lng: 54.3773 },
        "الشارقة": { lat: 25.3463, lng: 55.4209 },
        "الدوحة": { lat: 25.2854, lng: 51.5310 },
        "مسقط": { lat: 23.5859, lng: 58.4059 },
        "صلالة": { lat: 17.0151, lng: 54.0924 },
        "المنامة": { lat: 26.2285, lng: 50.5860 },
        "الكويت": { lat: 29.3759, lng: 47.9774 },
        
        // Yemen
        "صنعاء": { lat: 15.3694, lng: 44.1910 },
        "عدن": { lat: 12.7855, lng: 45.0186 },
        "تعز": { lat: 13.5790, lng: 44.0207 },
        
        // North Africa
        "تونس": { lat: 36.8065, lng: 10.1815 },
        "سوسة": { lat: 35.8256, lng: 10.6369 },
        "الرباط": { lat: 34.0209, lng: -6.8416 },
        "الدار البيضاء": { lat: 33.5731, lng: -7.5898 },
        "مراكش": { lat: 31.6295, lng: -7.9811 },
        "طنجة": { lat: 35.7595, lng: -5.8340 },
        "طرابلس الغرب": { lat: 32.8872, lng: 13.1913 },
        "بنغازي": { lat: 32.1167, lng: 20.0667 },
        "الخرطوم": { lat: 15.5007, lng: 32.5599 },
        
        // International
        "باريس": { lat: 48.8566, lng: 2.3522 },
        "لندن": { lat: 51.5074, lng: -0.1278 },
        "نيويورك": { lat: 40.7128, lng: -74.0060 },
        "واشنطن": { lat: 38.9072, lng: -77.0369 },
        "برلين": { lat: 52.5200, lng: 13.4050 },
        "إسطنبول": { lat: 41.0082, lng: 28.9784 },
        "اسطنبول": { lat: 41.0082, lng: 28.9784 },
        "أنقرة": { lat: 39.9334, lng: 32.8597 },
        "طوكيو": { lat: 35.6762, lng: 139.6503 },
        "سيدني": { lat: -33.8688, lng: 151.2093 }
    };

    /**
     * Resolves a location name offline using either the dictionary or a deterministic string hash
     * @param {string} locationName - Name of place
     * @returns {Object} { lat, lng } coordinates
     */
    const getCoordinates = (locationName) => {
        if (!locationName || typeof locationName !== "string") return null;
        const cleanName = locationName.trim();
        
        // 1. Direct key match or substring search
        for (const [key, coords] of Object.entries(offlineGeocodeDict)) {
            if (cleanName.includes(key) || key.includes(cleanName)) {
                return { ...coords };
            }
        }
        
        // 2. Fallback: Deterministic offset geocoding based on string hash.
        // This ensures every unique location renders somewhere near Middle East/North Africa.
        let hash = 0;
        for (let i = 0; i < cleanName.length; i++) {
            hash = cleanName.charCodeAt(i) + ((hash << 5) - hash);
        }
        
        const lat = 20 + Math.abs((hash % 1600) / 100); // Lat: [20, 36]
        const lng = 10 + Math.abs(((hash >> 4) % 4000) / 100); // Lng: [10, 50]
        return { lat, lng };
    };

    // Calculate bezier curve points between p1 and p2 for smooth migration flows
    const getBezierPoints = (p1, p2, pointsCount = 30) => {
        const points = [];
        const midLat = (p1.lat + p2.lat) / 2;
        const midLng = (p1.lng + p2.lng) / 2;
        
        // Shift control point slightly perpendicularly to lat/lng line
        const latOffset = (p2.lng - p1.lng) * 0.12;
        const lngOffset = (p1.lat - p2.lat) * 0.12;
        const control = { lat: midLat + latOffset, lng: midLng + lngOffset };
        
        for (let i = 0; i <= pointsCount; i++) {
            const t = i / pointsCount;
            const lat = (1 - t) * (1 - t) * p1.lat + 2 * (1 - t) * t * control.lat + t * t * p2.lat;
            const lng = (1 - t) * (1 - t) * p1.lng + 2 * (1 - t) * t * control.lng + t * t * p2.lng;
            points.push([lat, lng]);
        }
        return points;
    };

    // Populate Map Filter options dynamically based on active tree graph nodes
    const populateMapFilters = () => {
        if (!state.activeTreeGraph || !state.activeTreeGraph.nodes) return;
        
        const nodes = state.activeTreeGraph.nodes;
        
        // Unique big families & tribes
        const families = [...new Set(nodes.map(n => n.big_family).filter(Boolean))].sort();
        const tribes = [...new Set(nodes.map(n => n.tribe).filter(Boolean))].sort();
        
        mapFilterFamily.innerHTML = `<option value="all">كل العوائل</option>`;
        families.forEach(fam => {
            const opt = document.createElement("option");
            opt.value = fam;
            opt.textContent = fam;
            mapFilterFamily.appendChild(opt);
        });
        
        mapFilterTribe.innerHTML = `<option value="all">كل القبائل</option>`;
        tribes.forEach(tr => {
            const opt = document.createElement("option");
            opt.value = tr;
            opt.textContent = tr;
            mapFilterTribe.appendChild(opt);
        });
    };

    // Initialize Leaflet Map with Local World Contours GeoJSON offline map
    const initMap = async () => {
        if (leafletMap) return;
        
        leafletMap = L.map('map-canvas', {
            attributionControl: false,
            zoomControl: true,
            minZoom: 2,
            maxZoom: 10
        }).setView([28.0, 25.0], 3); // Centered on Algeria / MENA
        
        // Bypassing online tiles, loading vector GeoJSON world contours
        try {
            const response = await fetch("/static/js/world-countries.json");
            const data = await response.json();
            
            // Antique map styling
            worldGeoJSONLayer = L.geoJSON(data, {
                style: {
                    fillColor: '#ebd9c3', // premium warm cream vintage land
                    weight: 1.2,
                    color: '#7e644a', // vintage gold/brown border
                    opacity: 0.8,
                    fillOpacity: 0.95
                }
            }).addTo(leafletMap);
        } catch (err) {
            console.error("Error loading offline world map GeoJSON:", err);
        }
    };

    // Render nodes and routes on the map canvas
    const renderFamilyMap = () => {
        if (!leafletMap || !state.activeTreeGraph || !state.activeTreeGraph.nodes) return;
        
        // Clear existing markers and paths layers
        if (mapMarkersLayer) leafletMap.removeLayer(mapMarkersLayer);
        if (mapPathsLayer) leafletMap.removeLayer(mapPathsLayer);
        
        mapMarkersLayer = L.layerGroup().addTo(leafletMap);
        mapPathsLayer = L.layerGroup().addTo(leafletMap);
        
        const nodes = state.activeTreeGraph.nodes;
        const selectedFamily = mapFilterFamily.value;
        const selectedTribe = mapFilterTribe.value;
        const selectedRelation = mapFilterRelation.value;
        
        // Filter nodes
        const filteredNodes = nodes.filter(n => {
            if (selectedFamily !== "all" && n.big_family !== selectedFamily) return false;
            if (selectedTribe !== "all" && n.tribe !== selectedTribe) return false;
            return true;
        });
        
        const bounds = [];
        
        filteredNodes.forEach(person => {
            const birthPlace = person.birth_place;
            const currentPlace = person.death_place || person.birth_place; // fallback
            
            const birthCoords = getCoordinates(birthPlace);
            const currentCoords = getCoordinates(currentPlace);
            
            // Draw person marker at their current/death place
            if (currentCoords) {
                bounds.push([currentCoords.lat, currentCoords.lng]);
                
                // Avatar resolving
                let avatarUrl = person.avatar;
                if (!avatarUrl) {
                    avatarUrl = person.gender === "female" ? "/static/img/default-avatar-female.png" : "/static/img/default-avatar-male.png";
                }
                
                const genderClass = person.gender === "female" ? "female" : "male";
                const deceasedClass = person.death_date ? "deceased" : "";
                
                // Premium custom avatar icon inside a circle with gender/life borders
                const iconHTML = `
                    <div class="marker-avatar-container ${genderClass} ${deceasedClass}">
                        <img src="${avatarUrl}" alt="${escapeHtml(person.first_name)}" onerror="this.src='/static/img/default-avatar-male.png';">
                    </div>
                `;
                
                const customIcon = L.divIcon({
                    html: iconHTML,
                    className: 'custom-map-marker',
                    iconSize: [42, 42],
                    iconAnchor: [21, 21]
                });
                
                // Styled card inside the popup
                const popupHTML = `
                    <div class="map-popup-card">
                        <div class="map-popup-header">
                            <img src="${avatarUrl}" alt="${escapeHtml(person.first_name)}" onerror="this.src='/static/img/default-avatar-male.png';">
                            <div>
                                <h4>${escapeHtml(person.first_name)} ${escapeHtml(person.last_name)}</h4>
                                <span style="font-size: 10px; color: var(--text-secondary);">${person.gender === 'female' ? 'أنثى' : 'ذكر'} ${person.death_date ? '(متوفى)' : '(حي)'}</span>
                            </div>
                        </div>
                        <div class="map-popup-body">
                            ${birthPlace ? `<p><strong>مسقط الرأس:</strong> ${escapeHtml(birthPlace)}</p>` : ""}
                            ${person.death_place ? `<p><strong>مكان الوفاة:</strong> ${escapeHtml(person.death_place)}</p>` : ""}
                            ${person.big_family ? `<p><strong>العائلة الكبيرة:</strong> ${escapeHtml(person.big_family)}</p>` : ""}
                            ${person.tribe ? `<p><strong>القبيلة:</strong> ${escapeHtml(person.tribe)}</p>` : ""}
                        </div>
                    </div>
                `;
                
                L.marker([currentCoords.lat, currentCoords.lng], { icon: customIcon })
                    .bindPopup(popupHTML)
                    .addTo(mapMarkersLayer);
            }
            
            // Draw migration path if birth and death/current are different
            if (selectedRelation === "migration" && birthCoords && currentCoords && 
                (Math.abs(birthCoords.lat - currentCoords.lat) > 0.05 || Math.abs(birthCoords.lng - currentCoords.lng) > 0.05)) {
                
                // Draw curved bezier line between birth and death/current place
                const points = getBezierPoints(birthCoords, currentCoords);
                
                // Add elegant vintage burgundy dotted curve
                L.polyline(points, {
                    color: '#8c2d19',
                    weight: 2.2,
                    dashArray: '4, 6',
                    opacity: 0.85,
                    lineJoin: 'round'
                }).addTo(mapPathsLayer);
                
                // Draw a small circle pin at the birth location (acting as migration source)
                L.circleMarker([birthCoords.lat, birthCoords.lng], {
                    radius: 4,
                    fillColor: '#27AE60',
                    color: '#fff',
                    weight: 1.5,
                    opacity: 0.9,
                    fillOpacity: 0.9
                }).bindPopup(`<div style="direction: rtl; font-family: var(--font-ar); font-size:11px;">مكان ولادة <strong>${escapeHtml(person.first_name)}</strong>:<br>${escapeHtml(birthPlace)}</div>`)
                  .addTo(mapPathsLayer);
            }
        });
        
        // Fit bounds dynamically if we have points
        if (bounds.length > 0) {
            leafletMap.fitBounds(bounds, { padding: [40, 40], maxZoom: 8 });
        }
    };

    mapBtn.addEventListener("click", async () => {
        if (!state.activeTreeId) return;
        openModal(mapModal);
        
        // Wait for modal animation so Leaflet can calculate container dimensions
        setTimeout(async () => {
            await initMap();
            leafletMap.invalidateSize();
            populateMapFilters();
            
            // Reset filter values
            mapFilterFamily.value = "all";
            mapFilterTribe.value = "all";
            mapFilterRelation.value = "migration";
            
            renderFamilyMap();
        }, 320);
    });

    mapFilterFamily.addEventListener("change", renderFamilyMap);
    mapFilterTribe.addEventListener("change", renderFamilyMap);
    mapFilterRelation.addEventListener("change", renderFamilyMap);

    // --- KINSHIP API FUNCTIONS ---

    
    /**
     * حساب درجة القرابة بين شخصين (NEW - uses /api/kinship/calculate)
     * @param {number} person1Id - معرف الشخص الأول
     * @param {number} person2Id - معرف الشخص الثاني
     * @returns {Promise<Object>} - نتيجة القرابة
     */
    const calculateKinship = async (person1Id, person2Id) => {
        try {
            const result = await fetchAPI("/api/kinship/calculate", {
                method: "POST",
                body: JSON.stringify({ 
                    person1_id: person1Id, 
                    person2_id: person2Id 
                })
            });
            return result;
        } catch (err) {
            console.error("Kinship calculation error:", err);
            return null;
        }
    };

    /**
     * جلب جميع أقارب شخص معين (NEW - uses /api/kinship/relatives)
     * @param {string} treeId - معرف الشجرة
     * @param {number} personId - معرف الشخص
     * @param {number} maxDepth - الحد الأقصى للعمق
     * @returns {Promise<Object>} - قائمة الأقارب
     */
    const getPersonRelatives = async (treeId, personId, maxDepth = 5) => {
        try {
            const result = await fetchAPI(
                `/api/trees/${treeId}/people/${personId}/relatives?max_depth=${maxDepth}`
            );
            return result;
        } catch (err) {
            console.error("Get relatives error:", err);
            return null;
        }
    };

    /**
     * الحصول على وصف العلاقة بالعربية
     * @param {string} type - نوع العلاقة
     * @returns {string} - الوصف بالعربية
     */
    const getRelationshipLabel = (type) => {
        const labels = {
            "parent": "والد/والدة",
            "child": "ابن/ابنة",
            "sibling": "أخ/أخت",
            "spouse": "زوج/زوجة",
            "grandparent": "جد/جدة",
            "grandchild": "حفيد/حفيدة",
            "great_grandparent": "جَدّ أكبر",
            "great_grandchild": "حفيد بعيد",
            "uncle_aunt": "عم/عمة",
            "nephew_niece": "ابن/ابنة الأخ",
            "cousin": "ابن/ابنة العم",
            "parent_in_law": "حما/حماة",
            "child_in_law": "زوج/زوجة الابن",
            "sibling_in_law": "صهر/لالة",
            "step_parent": "أب/أم بالضرورة",
            "step_child": "ابن/ابنة بالضرورة",
            "step_sibling": "أخ/أخت بالضرورة"
        };
        return labels[type] || type;
    };

    // --- INITIALIZE RENDERER ---
    state.renderer = new FamilyTreeRenderer("canvas-container", {
        onNodeClick: (personId) => {
            showPersonDetails(personId);
        }
    });

    // Toolbar Buttons Events
    document.getElementById("zoom-in-btn").addEventListener("click", () => state.renderer.zoomIn());
    document.getElementById("zoom-out-btn").addEventListener("click", () => state.renderer.zoomOut());
    document.getElementById("zoom-reset-btn").addEventListener("click", () => state.renderer.resetZoom());
    
    document.getElementById("print-tree-btn").addEventListener("click", () => {
        window.print();
    });

    document.getElementById("export-png-btn").addEventListener("click", () => {
        // Simple export of SVG to Image helper
        const svgElement = document.querySelector(".svg-canvas");
        if (!svgElement) return;

        const serializer = new XMLSerializer();
        const svgString = serializer.serializeToString(svgElement);
        const svgBlob = new Blob([svgString], { type: "image/svg+xml;charset=utf-8" });
        const URL = window.URL || window.webkitURL || window;
        const blobURL = URL.createObjectURL(svgBlob);
        
        const image = new Image();
        image.onload = () => {
            const canvas = document.createElement("canvas");
            canvas.width = svgElement.clientWidth * 2; // High-res
            canvas.height = svgElement.clientHeight * 2;
            
            const context = canvas.getContext("2d");
            context.fillStyle = state.theme === "dark" ? "#121212" : "#F8F9FA";
            context.fillRect(0, 0, canvas.width, canvas.height);
            
            context.drawImage(image, 0, 0, canvas.width, canvas.height);
            
            const png = canvas.toDataURL("image/png");
            
            const downloadLink = document.createElement("a");
            downloadLink.href = png;
            downloadLink.download = `${activeTreeName.textContent || "family_tree"}.png`;
            document.body.appendChild(downloadLink);
            downloadLink.click();
            document.body.removeChild(downloadLink);
        };
        image.src = blobURL;
    });

    document.getElementById("export-gedcom-btn").addEventListener("click", async () => {
        if (!state.activeTreeId) return;
        try {
            const data = await fetchAPI(`/api/gedcom/export/${state.activeTreeId}`);
            const blob = new Blob([data.content], { type: "text/plain;charset=utf-8" });
            const url = URL.createObjectURL(blob);
            const downloadLink = document.createElement("a");
            downloadLink.href = url;
            downloadLink.download = data.filename || "family_tree.ged";
            document.body.appendChild(downloadLink);
            downloadLink.click();
            document.body.removeChild(downloadLink);
            URL.revokeObjectURL(url);
        } catch (err) {
            console.error("Failed to export GEDCOM:", err);
        }
    });

    document.getElementById("export-pdf-btn").addEventListener("click", async () => {
        if (!state.activeTreeId) return;
        const btn = document.getElementById("export-pdf-btn");
        const originalHtml = btn.innerHTML;
        btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i>`;
        btn.disabled = true;

        try {
            const token = state.token;
            const res = await fetch(`/api/trees/${state.activeTreeId}/export-pdf`, {
                headers: {
                    "Authorization": `Bearer ${token}`
                }
            });

            if (!res.ok) {
                const errData = await res.json();
                throw new Error(errData.detail || "تعذر تحميل كتاب الأنساب PDF");
            }

            const blob = await res.blob();
            const contentDisposition = res.headers.get("content-disposition");
            let filename = `${activeTreeName.textContent || "family_book"}.pdf`;
            if (contentDisposition) {
                const match = contentDisposition.match(/filename="?([^"]+)"?/);
                if (match && match[1]) {
                    filename = match[1];
                }
            }

            const url = URL.createObjectURL(blob);
            const downloadLink = document.createElement("a");
            downloadLink.href = url;
            downloadLink.download = filename;
            document.body.appendChild(downloadLink);
            downloadLink.click();
            document.body.removeChild(downloadLink);
            URL.revokeObjectURL(url);
        } catch (err) {
            console.error("Failed to export PDF book:", err);
            alert("خطأ أثناء تصدير كتاب الأنساب الفاخر: " + err.message);
        } finally {
            btn.innerHTML = originalHtml;
            btn.disabled = false;
        }
    });

    const gedcomFileInput = document.getElementById("gedcom-file-input");
    document.getElementById("import-gedcom-btn").addEventListener("click", () => {
        if (!state.activeTreeId) return;
        gedcomFileInput.value = "";
        gedcomFileInput.click();
    });

    gedcomFileInput.addEventListener("change", async () => {
        if (!state.activeTreeId || gedcomFileInput.files.length === 0) return;
        const file = gedcomFileInput.files[0];
        const content = await file.text();

        try {
            const result = await fetchAPI(`/api/gedcom/import/${state.activeTreeId}`, {
                method: "POST",
                body: JSON.stringify({ content })
            });
            alert(result.message);
            await drawTree();
        } catch (err) {
            console.error("Failed to import GEDCOM:", err);
        }
    });

    // --- INITIAL ACTIONS ---
    loadMe();
});
