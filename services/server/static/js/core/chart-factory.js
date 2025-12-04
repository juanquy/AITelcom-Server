/**
 * Chart Factory - Shared utilities for creating enhanced ECharts
 * Provides consistent theming, advanced features, and animations
 */

class ChartFactory {
    /**
     * Vibrant color palette for charts
     */
    static colors = [
        '#6366f1', // Indigo
        '#ec4899', // Pink
        '#8b5cf6', // Purple
        '#f59e0b', // Amber
        '#10b981', // Emerald
        '#3b82f6', // Blue
        '#f97316', // Orange
        '#14b8a6', // Teal
        '#ef4444', // Red
        '#a855f7', // Violet
        '#06b6d4', // Cyan
        '#84cc16', // Lime
    ];

    /**
     * Get color by index (cycles through palette)
     */
    static getColor(index) {
        return this.colors[index % this.colors.length];
    }

    static defaultTheme = {
        backgroundColor: 'transparent',
        textStyle: { color: '#e2e8f0' },
        title: {
            textStyle: { color: '#e2e8f0', fontSize: 16, fontWeight: 500 }
        },
        tooltip: {
            backgroundColor: 'rgba(15, 23, 42, 0.95)',
            borderColor: 'rgba(99, 102, 241, 0.5)',
            borderWidth: 1,
            textStyle: { color: '#e2e8f0' }
        },
        axisPointer: {
            lineStyle: { color: '#94a3b8' },
            crossStyle: { color: '#94a3b8' },
            label: { backgroundColor: '#6366f1' }
        }
    };

    /**
     * Get standard toolbox configuration
     */
    static getToolbox() {
        return {
            feature: {
                dataZoom: {
                    yAxisIndex: 'none',
                    title: { zoom: 'Zoom', back: 'Reset' }
                },
                restore: { title: 'Restore' },
                saveAsImage: {
                    pixelRatio: 2,
                    backgroundColor: '#0f172a',
                    title: 'Save as Image'
                },
                dataView: {
                    readOnly: true,
                    title: 'Data View',
                    lang: ['Data View', 'Close', 'Refresh']
                }
            },
            iconStyle: { borderColor: '#94a3b8' },
            emphasis: { iconStyle: { borderColor: '#6366f1' } }
        };
    }

    /**
     * Get standard dataZoom configuration
     */
    static getDataZoom() {
        return [
            {
                type: 'inside',
                start: 0,
                end: 100,
                zoomOnMouseWheel: true,
                moveOnMouseMove: true
            },
            {
                start: 0,
                end: 100,
                handleStyle: {
                    color: '#6366f1',
                    borderColor: '#818cf8'
                },
                dataBackground: {
                    lineStyle: { color: '#6366f1', opacity: 0.5 },
                    areaStyle: { color: '#6366f1', opacity: 0.2 }
                },
                textStyle: { color: '#94a3b8' },
                borderColor: 'rgba(255,255,255,0.1)'
            }
        ];
    }

    /**
     * Create an enhanced time-series chart
     * @param {string} elementId - DOM element ID
     * @param {Object} data - Chart data with series array
     * @param {Object} options - Additional options
     */
    static createTimeSeriesChart(elementId, data, options = {}) {
        const el = document.getElementById(elementId);
        if (!el) {
            console.error(`Element ${elementId} not found`);
            return null;
        }

        const chart = echarts.init(el, 'dark');

        const config = {
            ...this.defaultTheme,
            title: { text: options.title || '', ...this.defaultTheme.title },
            toolbox: this.getToolbox(),
            dataZoom: this.getDataZoom(),
            xAxis: {
                type: 'time',
                splitLine: { show: false },
                axisLabel: { color: '#94a3b8' },
                axisLine: { lineStyle: { color: 'rgba(255,255,255,0.1)' } }
            },
            yAxis: {
                type: 'value',
                name: options.yAxisName || '',
                nameTextStyle: { color: '#94a3b8' },
                splitLine: { lineStyle: { color: 'rgba(255,255,255,0.1)' } },
                axisLabel: {
                    color: '#94a3b8',
                    formatter: options.yAxisFormatter || ((val) => val)
                },
                axisLine: { lineStyle: { color: 'rgba(255,255,255,0.1)' } }
            },
            grid: { top: 80, bottom: 80, left: 70, right: 40 },
            tooltip: {
                ...this.defaultTheme.tooltip,
                trigger: 'axis',
                axisPointer: { type: 'cross', ...this.defaultTheme.axisPointer },
                formatter: options.tooltipFormatter
            },
            series: data.series.map((s, idx) => ({
                name: s.name,
                type: 'line',
                smooth: true,
                showSymbol: false,
                data: s.data,
                lineStyle: { width: 2 },
                areaStyle: options.showArea !== false ? {
                    opacity: 0.3,
                    color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                        { offset: 0, color: `rgba(99, 102, 241, ${0.5 - idx * 0.1})` },
                        { offset: 1, color: `rgba(99, 102, 241, 0)` }
                    ])
                } : undefined,
                emphasis: {
                    focus: 'series',
                    lineStyle: { width: 3 },
                    areaStyle: options.showArea !== false ? { opacity: 0.5 } : undefined
                },
                animation: true,
                animationDuration: 1000,
                animationEasing: 'cubicOut',
                animationDelay: idx * 100
            }))
        };

        chart.setOption(config);
        return chart;
    }

    /**
     * Create a gauge chart
     * @param {string} elementId - DOM element ID
     * @param {number} value - Current value
     * @param {Object} options - Configuration options
     */
    static createGaugeChart(elementId, value, options = {}) {
        const el = document.getElementById(elementId);
        if (!el) {
            console.error(`Element ${elementId} not found`);
            return null;
        }

        const chart = echarts.init(el, 'dark');

        chart.setOption({
            series: [{
                type: 'gauge',
                startAngle: 200,
                endAngle: -20,
                min: options.min || 0,
                max: options.max || 100,
                splitNumber: 10,
                axisLine: {
                    lineStyle: {
                        width: 8,
                        color: options.colors || [
                            [0.7, '#22c55e'],
                            [0.85, '#f59e0b'],
                            [1, '#ef4444']
                        ]
                    }
                },
                pointer: {
                    icon: 'path://M2.9,0.7L2.9,0.7c1.4,0,2.6,1.2,2.6,2.6v115c0,1.4-1.2,2.6-2.6,2.6l0,0c-1.4,0-2.6-1.2-2.6-2.6V3.3C0.3,1.9,1.4,0.7,2.9,0.7z',
                    width: 8,
                    length: '60%',
                    offsetCenter: [0, '5%'],
                    itemStyle: { color: 'auto' }
                },
                axisTick: {
                    length: 8,
                    lineStyle: { color: 'auto', width: 1 }
                },
                splitLine: {
                    length: 12,
                    lineStyle: { color: 'auto', width: 2 }
                },
                axisLabel: {
                    color: '#94a3b8',
                    fontSize: 10,
                    distance: -40
                },
                title: {
                    offsetCenter: [0, '80%'],
                    fontSize: 14,
                    color: '#94a3b8'
                },
                detail: {
                    fontSize: 24,
                    offsetCenter: [0, '50%'],
                    valueAnimation: true,
                    formatter: `{value}${options.unit || '%'}`,
                    color: 'auto'
                },
                data: [{ value, name: options.name || '' }]
            }]
        });

        return chart;
    }

    /**
     * Update chart with animation
     * @param {Object} chart - ECharts instance
     * @param {Object} newData - New data to update
     */
    static updateChartWithAnimation(chart, newData) {
        if (!chart) return;

        chart.setOption({
            series: newData.series ? newData.series.map(s => ({
                data: s.data,
                animation: true,
                animationDuration: 500,
                animationEasing: 'cubicOut'
            })) : newData
        });
    }
}

// Export for global use
window.ChartFactory = ChartFactory;
