/**
 * سُلالة - محرك رسم شجرة العائلة التفاعلي بالـ SVG
 * Sulalah - Interactive SVG Family Tree Renderer
 */

class FamilyTreeRenderer {
    constructor(containerId, options = {}) {
        this.container = document.getElementById(containerId);
        if (!this.container) throw new Error("Container not found");

        this.options = Object.assign({
            cardWidth: 180,
            cardHeight: 70,
            siblingSpacing: 40,
            generationSpacing: 100,
            onNodeClick: null
        }, options);

        this.svg = null;
        this.zoomGroup = null;

        // Zoom & Pan state
        this.zoom = 1.0;
        this.panX = 0;
        this.panY = 0;
        this.isPanning = false;
        this.startX = 0;
        this.startY = 0;

        this.initViewport();
    }

    initViewport() {
        this.container.innerHTML = "";
        
        // Create SVG element
        this.svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        this.svg.setAttribute("class", "svg-canvas");
        this.svg.setAttribute("width", "100%");
        this.svg.setAttribute("height", "100%");
        this.container.appendChild(this.svg);

        // Add main container group for zooming/panning
        this.zoomGroup = document.createElementNS("http://www.w3.org/2000/svg", "g");
        this.svg.appendChild(this.zoomGroup);

        this.updateTransform();
        this.setupPanAndZoom();
    }

    setupPanAndZoom() {
        // Drag to Pan
        this.container.addEventListener("mousedown", (e) => {
            if (e.target.closest(".svg-node-group")) return; // Don't drag when clicking a node
            this.isPanning = true;
            this.container.style.cursor = "grabbing";
            this.startX = e.clientX - this.panX;
            this.startY = e.clientY - this.panY;
        });

        window.addEventListener("mousemove", (e) => {
            if (!this.isPanning) return;
            this.panX = e.clientX - this.startX;
            this.panY = e.clientY - this.startY;
            this.updateTransform();
        });

        window.addEventListener("mouseup", () => {
            if (this.isPanning) {
                this.isPanning = false;
                this.container.style.cursor = "grab";
            }
        });

        // Wheel to Zoom
        this.container.addEventListener("wheel", (e) => {
            e.preventDefault();
            const zoomFactor = 1.1;
            const direction = e.deltaY < 0 ? 1 : -1;
            
            // Get mouse position relative to container
            const rect = this.container.getBoundingClientRect();
            const mouseX = e.clientX - rect.left;
            const mouseY = e.clientY - rect.top;

            // Zoom coordinate adjustment
            const prevZoom = this.zoom;
            if (direction > 0) {
                this.zoom = Math.min(this.zoom * zoomFactor, 2.5);
            } else {
                this.zoom = Math.max(this.zoom / zoomFactor, 0.15);
            }

            // Adjust panning so zoom is centered around mouse
            this.panX = mouseX - (mouseX - this.panX) * (this.zoom / prevZoom);
            this.panY = mouseY - (mouseY - this.panY) * (this.zoom / prevZoom);

            this.updateTransform();
        }, { passive: false });
    }

    updateTransform() {
        if (this.zoomGroup) {
            this.zoomGroup.setAttribute("transform", `translate(${this.panX}, ${this.panY}) scale(${this.zoom})`);
        }
    }

    zoomIn() {
        this.zoom = Math.min(this.zoom * 1.2, 2.5);
        this.updateTransform();
    }

    zoomOut() {
        this.zoom = Math.max(this.zoom / 1.2, 0.15);
        this.updateTransform();
    }

    resetZoom() {
        this.zoom = 1.0;
        this.panX = 0;
        this.panY = 0;
        this.updateTransform();
    }

    /**
     * Main Draw function
     */
    draw(graphData) {
        this.initViewport();
        if (!graphData || graphData.nodes.length === 0) {
            this.renderEmptyPlaceholder();
            return;
        }

        const nodes = graphData.nodes;
        const edges = graphData.edges;

        // 1. Build relationships mappings
        const parentOf = {};  // child_id -> [parent1_id, parent2_id]
        const spousesOf = {}; // person_id -> [spouse_id]
        const childrenOf = {}; // parent_id -> [child_id]

        nodes.forEach(n => {
            parentOf[n.id] = [];
            spousesOf[n.id] = [];
            childrenOf[n.id] = [];
        });

        edges.forEach(e => {
            if (e.type === "spouse") {
                spousesOf[e.source].push(e.target);
                spousesOf[e.target].push(e.source);
            } else if (e.type === "parent") {
                // source is parent, target is child
                parentOf[e.target].push(e.source);
                childrenOf[e.source].push(e.target);
            }
        });

        // 2. Simple Generation Assignment Algorithm
        const generations = {};
        const visited = new Set();

        // Assign levels recursively starting from founders
        const assignGen = (nodeId, currentGen) => {
            if (visited.has(nodeId)) return;
            visited.add(nodeId);
            
            generations[nodeId] = Math.max(generations[nodeId] || 0, currentGen);

            // Spouses are in the same generation
            spousesOf[nodeId].forEach(sId => {
                generations[sId] = Math.max(generations[sId] || 0, currentGen);
            });

            // Children are in G + 1
            childrenOf[nodeId].forEach(cId => {
                assignGen(cId, currentGen + 1);
            });
        };

        // Find founders (no parents registered in parentsOf list)
        const founders = nodes.filter(n => parentOf[n.id].length === 0).map(n => n.id);
        
        // If there are circular paths or no clear founders, default to first person
        if (founders.length === 0 && nodes.length > 0) {
            founders.push(nodes[0].id);
        }

        founders.forEach(fId => {
            assignGen(fId, 0);
        });

        // Make sure all nodes have generation values
        nodes.forEach(n => {
            if (generations[n.id] === undefined) {
                generations[n.id] = 0;
            }
        });

        // 3. Position Calculation (Family-Centric Cascading Layout)
        const genGroups = {};
        nodes.forEach(n => {
            const gen = generations[n.id];
            if (!genGroups[gen]) genGroups[gen] = [];
            genGroups[gen].push(n);
        });

        const coordinates = {};

        // Calculate positions layer by layer
        Object.keys(genGroups).forEach(genStr => {
            const gen = parseInt(genStr);
            const peopleInGen = genGroups[gen];
            const y = gen * (this.options.cardHeight + this.options.generationSpacing) + 50;

            const arrangedList = [];
            const processed = new Set();
            
            // First pass: Calculate ideal target X based on parents' X
            peopleInGen.forEach(p => {
                let parentAvgX = 0;
                let parentCount = 0;
                parentOf[p.id].forEach(pId => {
                    if (coordinates[pId]) {
                        // Parent's center X
                        parentAvgX += coordinates[pId].x;
                        parentCount++;
                    }
                });
                p._targetX = parentCount > 0 ? (parentAvgX / parentCount) : null;
            });
            
            // Sort by target X to keep siblings together
            peopleInGen.sort((a, b) => {
                if (a._targetX !== null && b._targetX !== null) return a._targetX - b._targetX;
                if (a._targetX !== null) return -1;
                if (b._targetX !== null) return 1;
                return 0;
            });

            // Second pass: Group with spouses
            peopleInGen.forEach(p => {
                if (processed.has(p.id)) return;
                arrangedList.push(p);
                processed.add(p.id);
                
                spousesOf[p.id].forEach(sId => {
                    const spouseObj = peopleInGen.find(x => x.id === sId);
                    if (spouseObj && !processed.has(sId)) {
                        arrangedList.push(spouseObj);
                        processed.add(sId);
                    }
                });
            });

            // Third pass: Assign actual X coordinates enforcing minimum spacing
            let currentX = 0;
            if (arrangedList.length > 0 && arrangedList[0]._targetX !== null) {
                // Try to start at the target X minus half width of the generation?
                // Just start at target X
                currentX = arrangedList[0]._targetX;
            }

            arrangedList.forEach(p => {
                if (p._targetX !== null && p._targetX > currentX) {
                    currentX = p._targetX;
                }
                coordinates[p.id] = { x: currentX, y };
                if (founders.includes(p.id)) coordinates[p.id].isFounder = true;
                
                currentX += this.options.cardWidth + this.options.siblingSpacing;
            });
            
            // Optional: Center the entire row if it's the root generation
            if (gen === 0 && arrangedList.length > 0) {
                const totalWidth = currentX - arrangedList[0]._targetX;
                const offset = -totalWidth / 2;
                arrangedList.forEach(p => {
                    coordinates[p.id].x += offset;
                });
            }
        });

        // 4. Render Edges (Links) with Smooth Bezier Curves
        const renderedMarriages = new Set();
        
        nodes.forEach(n => {
            const nCoords = coordinates[n.id];
            if (!nCoords) return;
            
            // Draw spouse marriage lines
            spousesOf[n.id].forEach(sId => {
                const sCoords = coordinates[sId];
                if (!sCoords) return;
                
                const marriageKey = [n.id, sId].sort().join("-");
                if (renderedMarriages.has(marriageKey)) return;
                renderedMarriages.add(marriageKey);

                const x1 = nCoords.x + this.options.cardWidth / 2;
                const y1 = nCoords.y + this.options.cardHeight / 2;
                const x2 = sCoords.x + this.options.cardWidth / 2;
                const y2 = sCoords.y + this.options.cardHeight / 2;

                const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
                path.setAttribute("d", `M ${x1} ${y1} L ${x2} ${y2}`);
                path.setAttribute("class", "svg-link marriage");
                this.zoomGroup.appendChild(path);

                // Find shared children and draw curved links
                const marriageChildren = childrenOf[n.id].filter(cId => childrenOf[sId].includes(cId));
                const midX = (x1 + x2) / 2;
                const midY = (y1 + y2) / 2;

                marriageChildren.forEach(cId => {
                    const cCoords = coordinates[cId];
                    if (!cCoords) return;

                    const childTopX = cCoords.x + this.options.cardWidth / 2;
                    const childTopY = cCoords.y;

                    // Smooth Bezier Curve
                    const curvePath = `M ${midX} ${midY} C ${midX} ${(midY + childTopY)/2}, ${childTopX} ${(midY + childTopY)/2}, ${childTopX} ${childTopY}`;

                    const childPath = document.createElementNS("http://www.w3.org/2000/svg", "path");
                    childPath.setAttribute("d", curvePath);
                    childPath.setAttribute("class", "svg-link parent-link");
                    this.zoomGroup.appendChild(childPath);
                });
            });

            // Handle Single Parent children (if parents are not married or only one registered)
            childrenOf[n.id].forEach(cId => {
                const cCoords = coordinates[cId];
                if (!cCoords) return;

                const otherParents = parentOf[cId].filter(pId => pId !== n.id);
                const hasMarriedParent = otherParents.some(pId => spousesOf[n.id].includes(pId));

                if (!hasMarriedParent) {
                    const parentBottomX = nCoords.x + this.options.cardWidth / 2;
                    const parentBottomY = nCoords.y + this.options.cardHeight;
                    const childTopX = cCoords.x + this.options.cardWidth / 2;
                    const childTopY = cCoords.y;

                    // Smooth Bezier Curve
                    const curvePath = `M ${parentBottomX} ${parentBottomY} C ${parentBottomX} ${(parentBottomY + childTopY)/2}, ${childTopX} ${(parentBottomY + childTopY)/2}, ${childTopX} ${childTopY}`;

                    const singlePath = document.createElementNS("http://www.w3.org/2000/svg", "path");
                    singlePath.setAttribute("d", curvePath);
                    singlePath.setAttribute("class", "svg-link parent-link");
                    this.zoomGroup.appendChild(singlePath);
                }
            });
        });

        // 5. Render Nodes (Cards)
        nodes.forEach(n => {
            const coords = coordinates[n.id];
            if (!coords) return;

            const isDeceased = n.death_date && n.death_date.trim() !== "";
            
            // Generate node styling based on gender and status
            let nodeBg = "var(--male-node)";
            let nodeStroke = "var(--male-border)";
            
            if (n.gender === "female") {
                nodeBg = "var(--female-node)";
                nodeStroke = "var(--female-border)";
            }
            if (isDeceased) {
                nodeBg = "var(--deceased-node)";
                nodeStroke = "var(--deceased-border)";
            }

            // Node group wrapper
            const g = document.createElementNS("http://www.w3.org/2000/svg", "g");
            g.setAttribute("class", `svg-node-group node-${n.id} ${coordinates[n.id].isFounder ? 'founder' : ''}`);
            g.style.setProperty("--node-bg", nodeBg);
            g.style.setProperty("--node-stroke", nodeStroke);

            // Card Rect
            const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
            rect.setAttribute("x", coords.x);
            rect.setAttribute("y", coords.y);
            rect.setAttribute("width", this.options.cardWidth);
            rect.setAttribute("height", this.options.cardHeight);
            rect.setAttribute("class", "svg-node-rect");
            if (isDeceased) {
                rect.setAttribute("stroke-dasharray", "4, 3");
            }
            g.appendChild(rect);

            // Define Clip Path for Avatar
            const defs = document.createElementNS("http://www.w3.org/2000/svg", "defs");
            const clipPath = document.createElementNS("http://www.w3.org/2000/svg", "clipPath");
            clipPath.setAttribute("id", `clip-${n.id}`);
            const circle = document.createElementNS("http://www.w3.org/2000/svg", "circle");
            circle.setAttribute("cx", coords.x + 35);
            circle.setAttribute("cy", coords.y + 35);
            circle.setAttribute("r", 23);
            clipPath.appendChild(circle);
            defs.appendChild(clipPath);
            g.appendChild(defs);

            // Avatar circle image
            const avatarX = coords.x + 12;
            const avatarY = coords.y + 12;

            const avatarImg = document.createElementNS("http://www.w3.org/2000/svg", "image");
            avatarImg.setAttribute("x", avatarX);
            avatarImg.setAttribute("y", avatarY);
            avatarImg.setAttribute("width", "46");
            avatarImg.setAttribute("height", "46");
            avatarImg.setAttribute("class", "svg-node-image");
            avatarImg.setAttribute("clip-path", `url(#clip-${n.id})`);
            
            const defaultAvatar = n.gender === "female" ? "/static/img/default-avatar-female.png" : "/static/img/default-avatar-male.png";
            avatarImg.setAttributeNS("http://www.w3.org/1999/xlink", "href", n.avatar || defaultAvatar);
            g.appendChild(avatarImg);

            // Text elements (Name and dates)
            const textX = coords.x + 65 + (this.options.cardWidth - 65) / 2;

            const nameText = document.createElementNS("http://www.w3.org/2000/svg", "text");
            nameText.setAttribute("x", textX);
            nameText.setAttribute("y", coords.y + 32);
            nameText.setAttribute("class", "svg-node-text-name");
            nameText.textContent = `${n.first_name} ${n.last_name}`;
            g.appendChild(nameText);

            const datesText = document.createElementNS("http://www.w3.org/2000/svg", "text");
            datesText.setAttribute("x", textX);
            datesText.setAttribute("y", coords.y + 50);
            datesText.setAttribute("class", "svg-node-text-dates");
            
            const birth = n.birth_date || "؟";
            const death = isDeceased ? n.death_date : "حاضر";
            datesText.textContent = `${birth} - ${death}`;
            g.appendChild(datesText);

            // Click action
            g.addEventListener("click", (e) => {
                e.stopPropagation();
                if (this.options.onNodeClick) {
                    this.options.onNodeClick(n.id);
                }
            });

            this.zoomGroup.appendChild(g);
        });

        // Center tree inside viewport initially
        this.centerTree(nodes, coordinates);
    }

    centerTree(nodes, coordinates) {
        if (nodes.length === 0) return;

        // Find bounds
        let minX = Infinity, maxX = -Infinity;
        let minY = Infinity, maxY = -Infinity;

        nodes.forEach(n => {
            const coords = coordinates[n.id];
            if (coords) {
                if (coords.x < minX) minX = coords.x;
                if (coords.x + this.options.cardWidth > maxX) maxX = coords.x + this.options.cardWidth;
                if (coords.y < minY) minY = coords.y;
                if (coords.y + this.options.cardHeight > maxY) maxY = coords.y + this.options.cardHeight;
            }
        });

        const treeWidth = maxX - minX;
        const treeHeight = maxY - minY;

        const viewWidth = this.container.clientWidth;
        const viewHeight = this.container.clientHeight;

        // Auto zoom-level to fit comfortable width
        const scaleX = viewWidth / (treeWidth + 100);
        const scaleY = viewHeight / (treeHeight + 100);
        this.zoom = Math.min(Math.max(Math.min(scaleX, scaleY), 0.5), 1.2);

        // Calculate centering coordinates
        this.panX = (viewWidth - treeWidth * this.zoom) / 2 - minX * this.zoom;
        this.panY = (viewHeight - treeHeight * this.zoom) / 2 - minY * this.zoom;

        this.updateTransform();
    }

    highlightNode(nodeId) {
        // Remove previous highlights
        this.svg.querySelectorAll(".svg-node-group").forEach(el => {
            el.classList.remove("svg-node-focused", "svg-node-dimmed");
        });
        this.svg.querySelectorAll(".svg-link").forEach(el => {
            el.classList.remove("svg-link-dimmed");
        });

        if (nodeId === null) return;

        // Dim everything else, highlight active node
        this.svg.querySelectorAll(".svg-node-group").forEach(el => {
            if (el.classList.contains(`node-${nodeId}`)) {
                el.classList.add("svg-node-focused");
            } else {
                el.classList.add("svg-node-dimmed");
            }
        });

        this.svg.querySelectorAll(".svg-link").forEach(el => {
            el.classList.add("svg-link-dimmed");
        });
    }

    renderEmptyPlaceholder() {
        this.container.innerHTML = `
            <div class="canvas-placeholder">
                <i class="fa-solid fa-folder-open placeholder-icon"></i>
                <h3>الشجرة فارغة تماماً</h3>
                <p>لم يتم تسجيل أي أفراد بعد في هذه الشجرة. ابدأ الآن بإضافة الشخص الأول والأساسي لتبدأ نمو شجرة عائلتك!</p>
            </div>
        `;
    }
}
