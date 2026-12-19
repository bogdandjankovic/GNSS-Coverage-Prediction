const DATA_URL = "constellations.json";

function makeSatelliteTrace(positions, names, name, color, size) {
    const x = [];
    const y = [];
    const z = [];
    const labels = [];

    for (let i = 0; i < positions.length; i++) {
        const p = positions[i];

        if (Array.isArray(p) && p.length >= 3) {
            x.push(p[0]);
            y.push(p[1]);
            z.push(p[2]);
            labels.push(names[i] || `${name} ${i + 1}`);
        }
    }

    return {
        type: "scatter3d",
        mode: "markers",
        x: x,
        y: y,
        z: z,

        name: `${name} (${x.length})`,

        text: labels,

        hovertemplate:
            "<b>%{text}</b><br>" +
            "X: %{x:.0f}<br>" +
            "Y: %{y:.0f}<br>" +
            "Z: %{z:.0f}" +
            "<extra></extra>",

        marker: {
            size: size || 4,
            color: color || "#00ff00",
            opacity: 0.95
        }
    };
}


function makeTrajectoryTrace(points, name, color) {

    if (!Array.isArray(points)) {
        return null;
    }

    const x = [];
    const y = [];
    const z = [];

    for (const p of points) {

        if (Array.isArray(p) && p.length >= 3) {
            x.push(p[0]);
            y.push(p[1]);
            z.push(p[2]);
        }
    }

    if (x.length === 0) {
        return null;
    }

    return {
        type: "scatter3d",
        mode: "lines",

        x: x,
        y: y,
        z: z,

        name: `${name} trajectory`,

        line: {
            color: color || "#ff0000",
            width: 4
        },

        hoverinfo: "skip"
    };
}


function createEarth(radius) {

    const x = [];
    const y = [];
    const z = [];

    const latitudeSteps = 30;
    const longitudeSteps = 50;

    for (let i = 0; i <= latitudeSteps; i++) {

        const phi = Math.PI * i / latitudeSteps;

        const rowX = [];
        const rowY = [];
        const rowZ = [];

        for (let j = 0; j <= longitudeSteps; j++) {

            const theta = 2 * Math.PI * j / longitudeSteps;

            rowX.push(
                radius *
                Math.sin(phi) *
                Math.cos(theta)
            );

            rowY.push(
                radius *
                Math.sin(phi) *
                Math.sin(theta)
            );

            rowZ.push(
                radius *
                Math.cos(phi)
            );
        }

        x.push(rowX);
        y.push(rowY);
        z.push(rowZ);
    }

    return {
        type: "surface",

        x: x,
        y: y,
        z: z,

        name: "Earth",

        showscale: false,

        opacity: 0.75,

        colorscale: [
            [0, "#12345b"],
            [1, "#2f6fa3"]
        ],

        hoverinfo: "skip"
    };
}


async function loadVisualization() {

    const status =
        document.getElementById("status");

    try {

        status.innerText =
            "Loading satellite data...";


        const response =
            await fetch(DATA_URL);


        if (!response.ok) {

            throw new Error(
                `HTTP error ${response.status}`
            );
        }


        const data =
            await response.json();


        console.log("Loaded data:", data);


        const traces = [];

        let totalSatellites = 0;


        /*
         * GPS
         */

        if (data.gps) {

            const gps = data.gps;

            if (gps.positions) {

                const gpsTrace =
                    makeSatelliteTrace(
                        gps.positions,
                        gps.names || [],
                        "GPS",
                        gps.color || "#00ff00",
                        gps.size || 5
                    );

                traces.push(gpsTrace);

                totalSatellites +=
                    gps.positions.length;
            }


            /*
             * GPS trajectories
             */

            if (gps.trajectories) {

                for (
                    let i = 0;
                    i < gps.trajectories.length;
                    i++
                ) {

                    const trajectory =
                        makeTrajectoryTrace(
                            gps.trajectories[i],
                            gps.names?.[i] ||
                                `GPS ${i + 1}`,
                            "#ff4444"
                        );

                    if (trajectory) {
                        traces.push(trajectory);
                    }
                }
            }
        }


        /*
         * STARLINK
         */

        if (data.starlink) {

            const starlink =
                data.starlink;


            if (starlink.positions) {

                const starlinkTrace =
                    makeSatelliteTrace(
                        starlink.positions,
                        starlink.names || [],
                        "Starlink",
                        starlink.color || "#00ffff",
                        starlink.size || 3
                    );

                traces.push(starlinkTrace);

                totalSatellites +=
                    starlink.positions.length;
            }
        }


        /*
         * Earth
         */

        const earth =
            createEarth(6371000);

        traces.unshift(earth);


        /*
         * Plotly layout
         */

        const layout = {

            title: {
                text:
                    `GPS + Starlink 3D Visualization — ${totalSatellites} Satellites`,
                font: {
                    color: "white",
                    size: 22
                }
            },

            paper_bgcolor: "#050505",

            plot_bgcolor: "#050505",

            font: {
                color: "white"
            },


            scene: {

                bgcolor: "#050505",

                aspectmode: "data",

                xaxis: {
                    title: "X (m)",
                    color: "white",
                    gridcolor: "#444444"
                },

                yaxis: {
                    title: "Y (m)",
                    color: "white",
                    gridcolor: "#444444"
                },

                zaxis: {
                    title: "Z (m)",
                    color: "white",
                    gridcolor: "#444444"
                }
            },


            legend: {
                font: {
                    color: "white"
                },

                bgcolor:
                    "rgba(0,0,0,0.5)"
            },


            margin: {
                l: 0,
                r: 0,
                t: 60,
                b: 0
            }
        };


        /*
         * Create 3D visualization
         */

        await Plotly.newPlot(
            "plot",
            traces,
            layout,
            {
                responsive: true
            }
        );


        status.innerText =
            `Loaded ${totalSatellites} satellites`;


        setTimeout(() => {

            status.style.display =
                "none";

        }, 3000);


    } catch (error) {

        console.error(error);

        status.innerText =
            "ERROR: Could not load constellations.json";

        status.style.background =
            "rgba(150,0,0,0.8)";
    }
}


loadVisualization();